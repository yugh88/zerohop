package io.zerohop.triage.config;

import io.zerohop.triage.people.Directory;
import java.util.Collection;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.core.convert.converter.Converter;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.security.web.authentication.preauth.AbstractPreAuthenticatedProcessingFilter;

/**
 * demo profile: X-Demo-User header resolved against people. Otherwise: OAuth2 resource server (JWT from the corporate
 * IdP, roles from a claim). Authorisation is method-level (@PreAuthorize) with roles ROLE_employee, ROLE_agent, ...
 */
@Configuration
@EnableMethodSecurity
public class SecurityConfig {
    static final String[] PUBLIC = {"/actuator/health/**", "/actuator/info", "/actuator/prometheus", "/v3/api-docs/**",
            "/swagger-ui/**", "/swagger-ui.html", "/error", "/api/approvals/act", "/api/approvals/act/preview"};

    private static HttpSecurity base(HttpSecurity http) throws Exception {
        return http.csrf(c -> c.disable())
                .cors(c -> { })
                .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .exceptionHandling(e -> e.authenticationEntryPoint(new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED)));
    }

    @Bean
    @Profile("demo")
    SecurityFilterChain demoChain(HttpSecurity http, Directory directory) throws Exception {
        return base(http)
                .addFilterBefore(new DemoAuthFilter(directory), AbstractPreAuthenticatedProcessingFilter.class)
                .authorizeHttpRequests(a -> a.requestMatchers(PUBLIC).permitAll()
                        .requestMatchers("/api/demo/personas").permitAll()
                        .anyRequest().authenticated())
                .build();
    }

    @Bean
    @Profile("!demo")
    SecurityFilterChain oidcChain(HttpSecurity http, @Value("${zerohop.roles-claim:roles}") String rolesClaim) throws Exception {
        JwtAuthenticationConverter converter = new JwtAuthenticationConverter();
        converter.setPrincipalClaimName("sub");
        converter.setJwtGrantedAuthoritiesConverter(roles(rolesClaim));
        return base(http)
                .oauth2ResourceServer(o -> o.jwt(j -> j.jwtAuthenticationConverter(converter)))
                .authorizeHttpRequests(a -> a.requestMatchers(PUBLIC).permitAll().anyRequest().authenticated())
                .build();
    }

    static Converter<Jwt, Collection<GrantedAuthority>> roles(String claim) {
        return jwt -> {
            List<String> roles = jwt.getClaimAsStringList(claim);
            return roles == null ? List.of()
                    : roles.stream().map(r -> (GrantedAuthority) new SimpleGrantedAuthority("ROLE_" + r)).toList();
        };
    }
}
