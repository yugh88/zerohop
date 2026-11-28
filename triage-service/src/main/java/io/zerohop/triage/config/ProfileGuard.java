package io.zerohop.triage.config;

import java.util.Arrays;
import java.util.List;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

/** Refuses to start when the header-based demo auth would be active in production. */
@Component
public class ProfileGuard {
    public ProfileGuard(Environment env) {
        check(Arrays.asList(env.getActiveProfiles()));
    }

    static void check(List<String> profiles) {
        if (profiles.contains("demo") && profiles.contains("prod")) {
            throw new IllegalStateException("Profiles 'demo' and 'prod' must never be active together (X-Demo-User auth)");
        }
    }
}
