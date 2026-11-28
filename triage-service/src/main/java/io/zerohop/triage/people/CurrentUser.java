package io.zerohop.triage.people;

import io.zerohop.triage.common.ApiException;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;

/** Resolves the authenticated principal (demo header or OIDC subject) to a {@link Person}. */
@Component
public class CurrentUser {
    private final Directory directory;

    public CurrentUser(Directory directory) {
        this.directory = directory;
    }

    public Person require() {
        Authentication auth = SecurityContextHolder.getContext().getAuthentication();
        if (auth == null || !auth.isAuthenticated() || auth.getName() == null) {
            throw new ApiException(HttpStatus.UNAUTHORIZED, "Unauthorized", "Sign in first", null);
        }
        return directory.find(auth.getName()).orElseThrow(() -> ApiException.forbidden("Unknown person " + auth.getName()));
    }
}
