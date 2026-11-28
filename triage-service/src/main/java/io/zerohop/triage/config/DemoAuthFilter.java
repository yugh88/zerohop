package io.zerohop.triage.config;

import io.zerohop.triage.people.Directory;
import io.zerohop.triage.people.Person;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.List;
import java.util.Optional;
import org.slf4j.MDC;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

/** Demo profile only: authenticates the persona named in the X-Demo-User header (no password). */
public class DemoAuthFilter extends OncePerRequestFilter {
    public static final String HEADER = "X-Demo-User";
    private final Directory directory;

    public DemoAuthFilter(Directory directory) {
        this.directory = directory;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        String id = request.getHeader(HEADER);
        if (id != null && !id.isBlank()) {
            Optional<Person> person = directory.find(id.trim());
            if (person.isEmpty()) {
                response.sendError(HttpServletResponse.SC_UNAUTHORIZED, "Unknown demo user");
                return;
            }
            List<SimpleGrantedAuthority> authorities = person.get().getRoles().stream()
                    .map(r -> new SimpleGrantedAuthority("ROLE_" + r)).toList();
            SecurityContextHolder.getContext()
                    .setAuthentication(UsernamePasswordAuthenticationToken.authenticated(person.get().getId(), null, authorities));
            MDC.put("actor", person.get().getId());
        }
        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove("actor");
        }
    }
}
