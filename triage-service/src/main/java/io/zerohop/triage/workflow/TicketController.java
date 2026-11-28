package io.zerohop.triage.workflow;

import io.zerohop.triage.people.CurrentUser;
import jakarta.validation.Valid;
import org.slf4j.MDC;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/tickets")
public class TicketController {
    private final TicketService service;
    private final TicketQueryService queries;
    private final QueueService queue;
    private final CurrentUser currentUser;

    public TicketController(TicketService service, TicketQueryService queries, QueueService queue, CurrentUser currentUser) {
        this.service = service;
        this.queries = queries;
        this.queue = queue;
        this.currentUser = currentUser;
    }

    /** Claims the next ticket by the team's dispatch order (size-aware with SLA guard for treatment, FIFO for control). */
    @PostMapping("/next")
    @PreAuthorize("hasRole('agent')")
    public TicketView takeNext() {
        var agent = currentUser.require();
        return service.get(queue.takeNext(agent).getId(), agent);
    }

    /** 201 for a new ticket; 200 with the original ticket when the Idempotency-Key was already used. */
    @PostMapping
    @PreAuthorize("hasRole('employee')")
    public ResponseEntity<TicketView> create(@Valid @RequestBody CreateTicketRequest req,
                                             @RequestHeader(name = "Idempotency-Key", required = false) String idempotencyKey) {
        TicketService.Created created = service.create(currentUser.require(), req, idempotencyKey);
        return ResponseEntity.status(created.existing() ? HttpStatus.OK : HttpStatus.CREATED).body(created.ticket());
    }

    @GetMapping
    public PageView<TicketView> list(@RequestParam(defaultValue = "mine") String scope, @RequestParam(required = false) String status,
                                     @RequestParam(required = false) String q, @RequestParam(defaultValue = "0") int page,
                                     @RequestParam(defaultValue = "25") int size, @RequestParam(required = false) String after) {
        return queries.list(currentUser.require(), scope, status, q, page, size, after);
    }

    @GetMapping("/{id}")
    public TicketView get(@PathVariable long id) {
        MDC.put("ticketId", String.valueOf(id));
        try {
            return service.get(id, currentUser.require());
        } finally {
            MDC.remove("ticketId");
        }
    }

    @PostMapping("/{id}/actions/{action}")
    public TicketView act(@PathVariable long id, @PathVariable String action, @RequestBody ActionRequest body) {
        MDC.put("ticketId", String.valueOf(id));
        try {
            return service.act(id, action, body, currentUser.require());
        } finally {
            MDC.remove("ticketId");
        }
    }

    @PostMapping("/{id}/followups")
    @PreAuthorize("hasRole('employee')")
    public TicketView followup(@PathVariable long id, @Valid @RequestBody FollowupRequest req) {
        return service.followup(id, req, currentUser.require());
    }
}
