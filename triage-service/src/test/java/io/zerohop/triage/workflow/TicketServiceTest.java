package io.zerohop.triage.workflow;

import static io.zerohop.triage.support.TestData.ANANYA;
import static io.zerohop.triage.support.TestData.LARS;
import static io.zerohop.triage.support.TestData.LOCKED;
import static io.zerohop.triage.support.TestData.NEHA;
import static io.zerohop.triage.support.TestData.RAHUL;
import static io.zerohop.triage.support.TestData.RAHUL_PEER;
import static io.zerohop.triage.support.TestData.TESSA;
import static io.zerohop.triage.support.TestData.VIKRAM;
import static io.zerohop.triage.support.TestData.WORN;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.zerohop.triage.common.ApiException;
import io.zerohop.triage.people.Person;
import io.zerohop.triage.routing.Arm;
import io.zerohop.triage.support.Fixtures;
import io.zerohop.triage.support.ServiceTestBase;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpStatus;

class TicketServiceTest extends ServiceTestBase {
    @Autowired
    TicketService service;
    @Autowired
    TicketRepository tickets;
    @Autowired
    RerouteFeedbackRepository feedback;

    static final Map<String, Object> VPN_FIELDS = Map.of("network", "Home Wi-Fi");

    TicketView createVpn(String who, String key) {
        classifyAs(Fixtures.vpnConnectivity());
        return service.create(person(who), new CreateTicketRequest("AnyConnect stuck on connecting", null, null, VPN_FIELDS, null), key).ticket();
    }

    TicketView act(TicketView t, String who, String action, ActionRequest body) {
        return service.act(t.id(), action, body, person(who));
    }

    static ActionRequest v(TicketView t) {
        return new ActionRequest(t.version(), null, null, null, null, null, null, null, null);
    }

    static ActionRequest msg(TicketView t, String message) {
        return new ActionRequest(t.version(), message, null, null, null, null, null, null, null);
    }

    static HttpStatus status(Throwable e) {
        return ((ApiException) e).status();
    }

    @Nested
    class Create {
        @Test
        void requiredFieldsOfTheDecidedIntentAreValidated() {
            classifyAs(Fixtures.vpnConnectivity());
            assertThatThrownBy(() -> service.create(person(TESSA), new CreateTicketRequest("AnyConnect stuck", null, null, Map.of(), null), null))
                    .isInstanceOf(ApiException.class)
                    .satisfies(e -> {
                        assertThat(status(e)).isEqualTo(HttpStatus.BAD_REQUEST);
                        assertThat(((ApiException) e).fieldErrors()).containsKey("fields.network");
                    });
            assertThatThrownBy(() -> service.create(person(TESSA),
                    new CreateTicketRequest("AnyConnect stuck", null, null, Map.of("network", "On the moon"), null), null))
                    .satisfies(e -> assertThat(((ApiException) e).fieldErrors()).containsKey("fields.network"));
            assertThat(tickets.count()).isZero();
        }

        @Test
        void autoRouteIsQueuedAtTheTeamAssignedWithSlaAndEvents() {
            TicketView t = createVpn(TESSA, null);
            assertThat(t.status()).isEqualTo(TicketStatus.QUEUED);
            assertThat(t.team().key()).isEqualTo("network_ops");
            assertThat(t.intent()).isEqualTo("vpn_connectivity");
            assertThat(t.routingDecision()).isEqualTo("auto");
            assertThat(t.arm()).isEqualTo(Arm.TREATMENT);
            assertThat(t.assignee()).isNotNull();
            assertThat(t.slaDueAt()).isEqualTo(t.createdAt().plus(Duration.ofHours(24)));
            assertThat(t.fields()).containsEntry("network", "Home Wi-Fi");
            assertThat(t.timeline()).extracting("type")
                    .containsExactly("created", "ticket_status_notified", "classified", "routed", "diagnostics_attached", "assigned");
            assertThat(count("select count(*) from outbox where aggregate_id = ?", t.id())).isEqualTo(6);
        }

        @Test
        void assignmentPicksTheLeastLoadedAgentTiesById() {
            TicketView first = createVpn(TESSA, null);
            TicketView second = createVpn(TESSA, null);
            assertThat(List.of(first.assignee().id(), second.assignee().id())).containsExactlyInAnyOrder(RAHUL, RAHUL_PEER);
            assertThat(first.assignee().id()).isEqualTo(RAHUL_PEER); // "u-ag-..." sorts before "u-agent-..."
        }

        @Test
        void idempotencyKeyReturnsTheSameTicket() {
            TicketView first = createVpn(TESSA, "6b1c3f5e-0000-4000-8000-000000000001");
            TicketService.Created again = service.create(person(TESSA),
                    new CreateTicketRequest("AnyConnect stuck on connecting", null, null, VPN_FIELDS, null), "6b1c3f5e-0000-4000-8000-000000000001");
            assertThat(again.existing()).isTrue();
            assertThat(again.ticket().id()).isEqualTo(first.id());
            assertThat(tickets.count()).isEqualTo(1);
        }

        @Test
        void idempotencyKeyOfSomeoneElseIsAConflict() {
            createVpn(TESSA, "k-1");
            classifyAs(Fixtures.vpnConnectivity());
            assertThatThrownBy(() -> service.create(person(ANANYA), new CreateTicketRequest("x", null, null, VPN_FIELDS, null), "k-1"))
                    .satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.CONFLICT));
        }

        @Test
        void askNeedsTheEmployeesChoiceFromTheOfferedOptions() {
            classifyAs(Fixtures.vpnAmbiguous());
            Person tessa = person(TESSA);
            assertThatThrownBy(() -> service.create(tessa, new CreateTicketRequest("vpn issue", null, null, Map.of(), null), null))
                    .satisfies(e -> assertThat(((ApiException) e).fieldErrors()).containsKey("confirmedIntent"));
            assertThatThrownBy(() -> service.create(tessa, new CreateTicketRequest("vpn issue", null, "laptop_slow", Map.of(), null), null))
                    .satisfies(e -> assertThat(((ApiException) e).fieldErrors()).containsKey("confirmedIntent"));
            TicketView t = service.create(tessa, new CreateTicketRequest("vpn issue", null, "vpn_connectivity", VPN_FIELDS, null), null).ticket();
            assertThat(t.routingDecision()).isEqualTo("disambiguated");
            assertThat(t.intent()).isEqualTo("vpn_connectivity");
            assertThat(t.team().key()).isEqualTo("network_ops");
        }

        @Test
        void serverDecidesWhateverTheClientSends() {
            classifyAs(Fixtures.vpnConnectivity());
            // Lars is in the control arm: a confirmedIntent from the client cannot buy him an automatic route.
            TicketView t = service.create(person(LARS),
                    new CreateTicketRequest("AnyConnect stuck", "laptop_performance", "vpn_connectivity", Map.of(), null), null).ticket();
            assertThat(t.routingDecision()).isEqualTo("legacy");
            assertThat(t.arm()).isEqualTo(Arm.CONTROL);
            assertThat(t.team().key()).isEqualTo("euc_support");
            assertThat(t.intent()).isNull();
            assertThat(t.prediction()).isEmpty(); // shadow prediction stays server-side
            assertThat(t.diagnostics()).isEmpty();
        }

        @Test
        void mlDownStillCreatesALegacyTicket() {
            TicketView t = service.create(person(TESSA), new CreateTicketRequest("VPN won't connect", "vpn_access", null, Map.of(), null), null)
                    .ticket();
            assertThat(t.routingDecision()).isEqualTo("legacy");
            assertThat(t.team().key()).isEqualTo("iam_access");
            assertThat(t.status()).isEqualTo(TicketStatus.QUEUED);
            assertThat(t.timeline()).extracting("type").doesNotContain("classified");
        }

        @Test
        void unclearTextGoesToTheTriageQueueUnassigned() {
            classifyAs(Fixtures.unclear());
            TicketView t = service.create(person(TESSA), new CreateTicketRequest("help pls", "vpn_access", null, Map.of(), null), null).ticket();
            assertThat(t.status()).isEqualTo(TicketStatus.TRIAGE);
            assertThat(t.team().key()).isEqualTo("service_desk");
            assertThat(t.assignee()).isNull();
            assertThat(t.prediction()).containsEntry("decision", "TRIAGE");
        }

        @Test
        void securityTextIsRuleRoutedAtPriorityOne() {
            classifyAs(Fixtures.vpnConnectivity());
            TicketView t = service.create(person(LARS), new CreateTicketRequest("I clicked a phishing link", "email_issue", null, Map.of(), null),
                    null).ticket();
            assertThat(t.routingDecision()).isEqualTo("rule");
            assertThat(t.team().key()).isEqualTo("security_ops");
            assertThat(t.priority()).isEqualTo(1);
            assertThat(t.slaDueAt()).isEqualTo(t.createdAt().plus(Duration.ofHours(4)));
        }

        @Test
        void diagnosticsTurnAnanyasVpnTicketIntoAnAccessRequest() {
            TicketView t = createVpn(ANANYA, null);
            assertThat(t.intent()).isEqualTo("vpn_new_access");
            assertThat(t.team().key()).isEqualTo("iam_access");
            assertThat(t.privileged()).isTrue();
            assertThat(t.status()).isEqualTo(TicketStatus.AWAITING_APPROVAL);
            assertThat(t.assignee()).isNull();
            assertThat(t.approval().approver().name()).isEqualTo("Erik Lindqvist");
            assertThat(t.approval().status()).isEqualTo("pending");
            assertThat(t.fields()).containsEntry("vpn_profile", "Corporate (standard)").containsKey("business_reason");
            assertThat(t.timeline()).extracting("type").contains("intent_corrected");
            assertThat(t.timeline()).filteredOn(e -> e.type().equals("intent_corrected")).singleElement()
                    .satisfies(e -> assertThat(e.data()).containsEntry("from", "vpn_connectivity").containsEntry("to", "vpn_new_access"));
            assertThat(t.diagnostics()).containsKey("correction");
        }

        @Test
        void accessFieldsAnsweredAtIntakeAreKeptInsteadOfPrefilled() {
            classifyAs(Fixtures.vpnConnectivity());
            TicketView t = service.create(person(ANANYA), new CreateTicketRequest("VPN won't connect from home", null, null,
                    Map.of("vpn_profile", "Engineering lab", "business_reason", "5G lab testing"), null), null).ticket();
            assertThat(t.intent()).isEqualTo("vpn_new_access");
            assertThat(t.status()).isEqualTo(TicketStatus.AWAITING_APPROVAL);
            assertThat(t.fields()).containsEntry("vpn_profile", "Engineering lab").containsEntry("business_reason", "5G lab testing");
            assertThat(t.approval().action()).isEqualTo("vpn.grant:engineering-lab");
            assertThat(t.timeline()).filteredOn(e -> e.type().equals("intent_corrected")).singleElement()
                    .satisfies(e -> assertThat((java.util.List<?>) e.data().get("prefilled")).isEmpty());
        }

        @Test
        void correctedIntentFieldsAreValidatedWhenNeitherSetIsComplete() {
            classifyAs(Fixtures.vpnConnectivity());
            assertThatThrownBy(() -> service.create(person(ANANYA), new CreateTicketRequest("VPN won't connect", null, null,
                    Map.of("vpn_profile", "Engineering lab"), null), null))
                    .satisfies(e -> assertThat(((ApiException) e).fieldErrors()).containsKey("fields.business_reason"));
        }

        @Test
        void lockedAccountBecomesPasswordReset() {
            TicketView t = createVpn(LOCKED, null);
            assertThat(t.intent()).isEqualTo("password_reset");
            assertThat(t.team().key()).isEqualTo("iam_access");
        }

        @Test
        void wornLaptopBecomesHardware() {
            classifyAs(Fixtures.laptopSlow());
            TicketView t = service.create(person(WORN), new CreateTicketRequest("laptop really slow", null, null, Map.of("since_when", "Today"),
                    null), null).ticket();
            assertThat(t.intent()).isEqualTo("laptop_hardware");
            assertThat(t.team().key()).isEqualTo("hardware_services");
        }
    }

    @Nested
    class Actions {
        @Test
        void claimRequestInfoReplyResolveConfirm() {
            TicketView t = createVpn(TESSA, null);
            t = act(t, RAHUL, "claim", v(t));
            assertThat(t.status()).isEqualTo(TicketStatus.IN_PROGRESS);
            assertThat(t.assignee().id()).isEqualTo(RAHUL);
            t = act(t, RAHUL, "request-info", msg(t, "Which Wi-Fi?"));
            assertThat(t.status()).isEqualTo(TicketStatus.AWAITING_EMPLOYEE);
            t = act(t, TESSA, "reply", msg(t, "Home"));
            assertThat(t.status()).isEqualTo(TicketStatus.IN_PROGRESS);
            t = act(t, RAHUL, "resolve", new ActionRequest(t.version(), null, null, null, null, null, null, "Reset the adapter", null));
            assertThat(t.status()).isEqualTo(TicketStatus.RESOLVED);
            assertThat(t.resolvedAt()).isNotNull();
            assertThat(t.allowedActions()).containsExactly("comment"); // no workflow actions for Rahul once resolved
            TicketView forTessa = service.get(t.id(), person(TESSA));
            assertThat(forTessa.allowedActions()).contains("confirm", "reopen");
            t = act(t, TESSA, "confirm", new ActionRequest(t.version(), null, null, null, null, null, null, null, 5));
            assertThat(t.status()).isEqualTo(TicketStatus.CLOSED);
            assertThat(t.csat()).isEqualTo(5);
            assertThat(t.closedAt()).isNotNull();
        }

        @Test
        void csatMustBeOneToFive() {
            TicketView t = resolvedTicket();
            TicketView r = t;
            assertThatThrownBy(() -> act(r, TESSA, "confirm", new ActionRequest(r.version(), null, null, null, null, null, null, null, 9)))
                    .satisfies(e -> assertThat(((ApiException) e).fieldErrors()).containsKey("csat"));
        }

        @Test
        void staleVersionIsAConflict() {
            TicketView t = createVpn(TESSA, null);
            act(t, RAHUL, "claim", v(t));
            assertThatThrownBy(() -> act(t, RAHUL, "comment", msg(t, "hi")))
                    .satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.CONFLICT));
        }

        @Test
        void wrongPersonIsForbiddenAndWrongStatusIsAConflict() {
            TicketView t = createVpn(TESSA, null);
            assertThatThrownBy(() -> act(t, VIKRAM, "claim", v(t))).satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.FORBIDDEN));
            assertThatThrownBy(() -> act(t, ANANYA, "comment", msg(t, "x"))).satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.FORBIDDEN));
            assertThatThrownBy(() -> act(t, TESSA, "confirm", v(t))).satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.CONFLICT));
            assertThatThrownBy(() -> act(t, RAHUL, "teleport", v(t))).satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.NOT_FOUND));
            assertThatThrownBy(() -> act(t, RAHUL, "claim", new ActionRequest(null, null, null, null, null, null, null, null, null)))
                    .satisfies(e -> assertThat(((ApiException) e).fieldErrors()).containsKey("version"));
        }

        @Test
        void rerouteNeedsAValidReasonAndWritesFeedback() {
            TicketView t = createVpn(TESSA, null);
            assertThatThrownBy(() -> act(t, RAHUL, "reroute", new ActionRequest(t.version(), null, null, "iam_access", null, null, null, null, null)))
                    .satisfies(e -> assertThat(((ApiException) e).fieldErrors()).containsKey("reason"));
            assertThatThrownBy(() -> act(t, RAHUL, "reroute",
                    new ActionRequest(t.version(), null, null, "iam_access", null, "because", null, null, null)))
                    .satisfies(e -> assertThat(((ApiException) e).fieldErrors()).containsEntry("reason", "Unknown reason"));
            assertThatThrownBy(() -> act(t, RAHUL, "reroute",
                    new ActionRequest(t.version(), null, null, "network_ops", null, "wrong_intent", null, null, null)))
                    .satisfies(e -> assertThat(((ApiException) e).fieldErrors()).containsKey("toTeam"));
            assertThat(feedback.count()).isZero();

            TicketView r = act(t, RAHUL, "reroute",
                    new ActionRequest(t.version(), null, null, null, "vpn_mfa", "wrong_intent", "It's the token", null, null));
            assertThat(r.team().key()).isEqualTo("iam_access");
            assertThat(r.intent()).isEqualTo("vpn_mfa");
            assertThat(r.rerouteCount()).isEqualTo(1);
            assertThat(r.status()).isEqualTo(TicketStatus.QUEUED);
            assertThat(r.assignee()).isNull();
            assertThat(feedback.findByTicketId(t.id())).singleElement().satisfies(f -> {
                assertThat(f.getFromTeam()).isEqualTo("network_ops");
                assertThat(f.getToTeam()).isEqualTo("iam_access");
                assertThat(f.getReason()).isEqualTo("wrong_intent");
                assertThat(f.getRoutingDecision()).isEqualTo("auto");
                assertThat(f.getModelConfidence()).isEqualTo(0.99);
                assertThat(f.getText()).isEqualTo("AnyConnect stuck on connecting");
            });
            // Rahul's team no longer owns it
            assertThatThrownBy(() -> service.get(r.id(), person(RAHUL))).satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.FORBIDDEN));
        }

        @Test
        void rerouteIntentMustBelongToTheTeam() {
            TicketView t = createVpn(TESSA, null);
            assertThatThrownBy(() -> act(t, RAHUL, "reroute",
                    new ActionRequest(t.version(), null, null, "hardware_services", "vpn_mfa", "wrong_intent", null, null, null)))
                    .satisfies(e -> assertThat(((ApiException) e).fieldErrors()).containsKey("toIntent"));
        }

        @Test
        void reopenWithinSevenDaysRestoresTheLastTeam() {
            TicketView t = resolvedTicket();
            clock.advance(Duration.ofDays(6));
            TicketView r = act(t, TESSA, "reopen", new ActionRequest(t.version(), null, null, null, null, "Still broken", null, null, null));
            assertThat(r.status()).isEqualTo(TicketStatus.QUEUED);
            assertThat(r.team().key()).isEqualTo("network_ops");
            assertThat(r.reopenCount()).isEqualTo(1);
            assertThat(r.resolvedAt()).isNull();
        }

        @Test
        void reopenAfterSevenDaysIsRefused() {
            TicketView t = resolvedTicket();
            clock.advance(Duration.ofDays(8));
            assertThat(service.get(t.id(), person(TESSA)).allowedActions()).doesNotContain("reopen");
            assertThatThrownBy(() -> act(t, TESSA, "reopen", new ActionRequest(t.version(), null, null, null, null, "late", null, null, null)))
                    .satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.CONFLICT));
        }

        @Test
        void closedTicketCanStillBeReopenedInsideTheWindow() {
            TicketView t = resolvedTicket();
            t = act(t, TESSA, "confirm", v(t));
            TicketView r = act(t, TESSA, "reopen", new ActionRequest(t.version(), null, null, null, null, "Came back", null, null, null));
            assertThat(r.status()).isEqualTo(TicketStatus.QUEUED);
            assertThat(r.closedAt()).isNull();
        }

        @Test
        void triageAgentRoutesAnUnclearTicketAndFeedbackIsStored() {
            classifyAs(Fixtures.unclear());
            TicketView t = service.create(person(TESSA), new CreateTicketRequest("help pls", "vpn_access", null, Map.of(), null), null).ticket();
            assertThat(service.get(t.id(), person(NEHA)).allowedActions()).contains("triage", "resolve");
            TicketView r = act(t, NEHA, "triage", new ActionRequest(t.version(), null, "laptop_slow", null, null, null, null, null, null));
            assertThat(r.status()).isEqualTo(TicketStatus.QUEUED);
            assertThat(r.team().key()).isEqualTo("euc_support");
            assertThat(r.assignee().id()).isEqualTo(VIKRAM);
            assertThat(feedback.findByTicketId(t.id())).singleElement().satisfies(f -> assertThat(f.getReason()).isEqualTo("triaged"));
            assertThat(r.firstAssignedAt()).isNotNull();
        }

        @Test
        void triageWithUnknownIntentIsRejected() {
            classifyAs(Fixtures.unclear());
            TicketView t = service.create(person(TESSA), new CreateTicketRequest("help pls", "vpn_access", null, Map.of(), null), null).ticket();
            assertThatThrownBy(() -> act(t, NEHA, "triage", new ActionRequest(t.version(), null, "nope", null, null, null, null, null, null)))
                    .satisfies(e -> assertThat(((ApiException) e).fieldErrors()).containsKey("intent"));
        }

        @Test
        void requesterCanCancelAnOpenTicket() {
            TicketView t = createVpn(TESSA, null);
            TicketView c = act(t, TESSA, "cancel", v(t));
            assertThat(c.status()).isEqualTo(TicketStatus.CANCELLED);
            assertThat(c.allowedActions()).isEmpty();
        }

        @Test
        void commentIsAnEventOnly() {
            TicketView t = createVpn(TESSA, null);
            TicketView c = act(t, TESSA, "comment", msg(t, "It's urgent"));
            assertThat(c.status()).isEqualTo(TicketStatus.QUEUED);
            assertThat(c.timeline()).last().satisfies(e -> {
                assertThat(e.type()).isEqualTo("commented");
                assertThat(e.actorName()).isEqualTo("Tessa Test");
            });
            assertThatThrownBy(() -> act(c, TESSA, "comment", msg(c, " ")))
                    .satisfies(e -> assertThat(((ApiException) e).fieldErrors()).containsKey("message"));
        }

        TicketView resolvedTicket() {
            TicketView t = createVpn(TESSA, null);
            t = act(t, RAHUL, "claim", v(t));
            return act(t, RAHUL, "resolve", new ActionRequest(t.version(), null, null, null, null, null, null, "Fixed", null));
        }
    }

    @Nested
    class Followups {
        @Test
        void followupCountsARepeatContactAndReopensAResolvedTicket() {
            TicketView t = createVpn(TESSA, null);
            t = act(t, RAHUL, "claim", v(t));
            t = act(t, RAHUL, "resolve", new ActionRequest(t.version(), null, null, null, null, null, null, "Fixed", null));
            TicketView f = service.followup(t.id(), new FollowupRequest("It dropped again"), person(TESSA));
            assertThat(f.duplicateCount()).isEqualTo(1);
            assertThat(f.status()).isEqualTo(TicketStatus.QUEUED);
            assertThat(f.timeline()).extracting("type").endsWith("followup", "ticket_status_notified");
        }

        @Test
        void onlyTheRequesterCanAddAFollowup() {
            TicketView t = createVpn(TESSA, null);
            assertThatThrownBy(() -> service.followup(t.id(), new FollowupRequest("me too"), person(ANANYA)))
                    .satisfies(e -> assertThat(status(e)).isEqualTo(HttpStatus.FORBIDDEN));
        }
    }
}
