package io.zerohop.triage.config;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.zerohop.triage.ml.MlClient;
import io.zerohop.triage.support.TestData;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

/** Without the demo profile: OAuth2 resource server only, the demo header means nothing. */
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class OidcSecurityIT {
    @Autowired
    MockMvc mvc;
    @Autowired
    JdbcTemplate jdbc;
    @MockBean
    MlClient ml;

    @BeforeEach
    void people() {
        TestData.reset(jdbc);
    }

    @Test
    void demoHeaderIsRejectedWithoutTheDemoProfile() throws Exception {
        mvc.perform(get("/api/me").header("X-Demo-User", TestData.YUGH)).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/demo/personas")).andExpect(status().isUnauthorized());
    }

    @Test
    void jwtSubjectAndRolesClaimAuthenticate() throws Exception {
        mvc.perform(get("/api/me").with(jwt().jwt(j -> j.subject(TestData.ANANYA).claim("roles", java.util.List.of("employee")))
                        .authorities(new SimpleGrantedAuthority("ROLE_employee"))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.id").value(TestData.ANANYA));
        mvc.perform(get("/api/dashboard/summary").with(jwt().jwt(j -> j.subject(TestData.ANANYA))
                        .authorities(new SimpleGrantedAuthority("ROLE_employee"))))
                .andExpect(status().isForbidden());
    }

    @Test
    void rolesClaimConverterMapsToRoleAuthorities() {
        var converter = SecurityConfig.roles("roles");
        var token = org.springframework.security.oauth2.jwt.Jwt.withTokenValue("t").header("alg", "none").subject("u")
                .claim("roles", java.util.List.of("admin", "analyst")).build();
        org.assertj.core.api.Assertions.assertThat(converter.convert(token)).extracting("authority")
                .containsExactly("ROLE_admin", "ROLE_analyst");
        var none = org.springframework.security.oauth2.jwt.Jwt.withTokenValue("t").header("alg", "none").subject("u").build();
        org.assertj.core.api.Assertions.assertThat(converter.convert(none)).isEmpty();
    }
}
