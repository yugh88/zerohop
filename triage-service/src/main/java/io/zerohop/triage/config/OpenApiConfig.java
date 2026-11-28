package io.zerohop.triage.config;

import io.swagger.v3.oas.models.Components;
import io.swagger.v3.oas.models.OpenAPI;
import io.swagger.v3.oas.models.info.Info;
import io.swagger.v3.oas.models.security.SecurityRequirement;
import io.swagger.v3.oas.models.security.SecurityScheme;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** springdoc at /swagger-ui.html. Bearer JWT in production; X-Demo-User header in the demo profile. */
@Configuration
public class OpenApiConfig {
    @Bean
    OpenAPI zerohopOpenApi() {
        return new OpenAPI()
                .info(new Info().title("ZeroHop triage-service").version("1.0.0")
                        .description("Intake, routing policy, workflow, approvals and pilot analytics. Errors are RFC 7807 ProblemDetail."))
                .components(new Components()
                        .addSecuritySchemes("bearer", new SecurityScheme().type(SecurityScheme.Type.HTTP).scheme("bearer").bearerFormat("JWT"))
                        .addSecuritySchemes("demoUser", new SecurityScheme().type(SecurityScheme.Type.APIKEY).in(SecurityScheme.In.HEADER)
                                .name("X-Demo-User")))
                .addSecurityItem(new SecurityRequirement().addList("bearer"))
                .addSecurityItem(new SecurityRequirement().addList("demoUser"));
    }
}
