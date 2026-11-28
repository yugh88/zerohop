package io.zerohop.triage.diagnostics;

import static org.assertj.core.api.Assertions.assertThat;

import io.zerohop.triage.taxonomy.Taxonomy;
import io.zerohop.triage.taxonomy.TaxonomyLoader;
import java.util.List;
import org.junit.jupiter.api.Test;

class DiagnosticsServiceTest {
    static final Taxonomy TAX = TaxonomyLoader.fromClasspath();
    static final IdentitySnapshot HEALTHY_ID = new IdentitySnapshot(true, false, List.of("vpn-corporate"), true, "5.1.4");
    static final EndpointSnapshot HEALTHY_EP = new EndpointSnapshot(20, 40, 50, 2, 0, 90, 0);

    static DiagnosticsService with(IdentitySnapshot id, EndpointSnapshot ep) {
        return new DiagnosticsService(e -> id, e -> ep, TAX);
    }

    @Test
    void vpnConnectivityWithoutVpnGroupBecomesNewAccess() {
        DiagnosticsResult r = with(new IdentitySnapshot(true, false, List.of(), true, "5.1"), HEALTHY_EP).run("vpn_connectivity", "x").orElseThrow();
        assertThat(r.correction()).hasValueSatisfying(c -> {
            assertThat(c.fromIntent()).isEqualTo("vpn_connectivity");
            assertThat(c.toIntent()).isEqualTo("vpn_new_access");
            assertThat(c.finding()).isEqualTo("No VPN entitlement on account");
        });
        assertThat(r.source()).isEqualTo("identity");
    }

    @Test
    void lockedAccountOnVpnIntentsBecomesPasswordResetAndWinsOverEntitlement() {
        IdentitySnapshot locked = new IdentitySnapshot(true, true, List.of(), true, "5.1");
        assertThat(with(locked, HEALTHY_EP).run("vpn_connectivity", "x").orElseThrow().correction())
                .hasValueSatisfying(c -> assertThat(c.toIntent()).isEqualTo("password_reset"));
        assertThat(with(locked, HEALTHY_EP).run("vpn_mfa", "x").orElseThrow().correction())
                .hasValueSatisfying(c -> assertThat(c.toIntent()).isEqualTo("password_reset"));
    }

    @Test
    void mfaNotEnrolledIsAFindingWithSelfServiceRecommendation() {
        DiagnosticsResult r = with(new IdentitySnapshot(true, false, List.of("vpn-corporate"), false, "5.1"), HEALTHY_EP)
                .run("vpn_mfa", "x").orElseThrow();
        assertThat(r.correction()).isEmpty();
        assertThat(r.findings()).extracting(Finding::message).containsExactly("No MFA method registered");
        assertThat(r.recommendations()).extracting(Recommendation::selfService).containsExactly("mfa_reregistration");
    }

    @Test
    void slowLaptopWithWornBatteryOrThermalShutdownsBecomesHardware() {
        assertThat(with(HEALTHY_ID, new EndpointSnapshot(20, 40, 50, 2, 0, 55, 0)).run("laptop_slow", "x").orElseThrow().correction())
                .hasValueSatisfying(c -> {
                    assertThat(c.toIntent()).isEqualTo("laptop_hardware");
                    assertThat(c.evidence()).containsEntry("batteryHealthPct", 55);
                });
        assertThat(with(HEALTHY_ID, new EndpointSnapshot(20, 40, 50, 2, 0, 90, 3)).run("laptop_slow", "x").orElseThrow().correction())
                .hasValueSatisfying(c -> assertThat(c.toIntent()).isEqualTo("laptop_hardware"));
        assertThat(with(HEALTHY_ID, new EndpointSnapshot(20, 40, 50, 2, 0, 60, 2)).run("laptop_slow", "x").orElseThrow().correction())
                .isEmpty();
    }

    @Test
    void slowLaptopRecommendationsForUptimeDiskAndUpdates() {
        DiagnosticsResult r = with(HEALTHY_ID, new EndpointSnapshot(20, 40, 8, 15, 2, 90, 0)).run("laptop_slow", "x").orElseThrow();
        assertThat(r.correction()).isEmpty();
        assertThat(r.recommendations()).extracting(Recommendation::code).containsExactly("restart", "disk_cleanup", "install_updates");
        assertThat(r.findings()).extracting(Finding::code).containsExactly("long_uptime", "low_disk", "pending_updates");
    }

    @Test
    void boundariesAreStrict() {
        DiagnosticsResult r = with(HEALTHY_ID, new EndpointSnapshot(20, 40, 10, 14, 0, 90, 0)).run("laptop_slow", "x").orElseThrow();
        assertThat(r.findings()).isEmpty();
        assertThat(r.recommendations()).isEmpty();
    }

    @Test
    void diskIntentRecommendsCleanup() {
        DiagnosticsResult r = with(HEALTHY_ID, new EndpointSnapshot(20, 40, 5, 1, 0, 90, 0)).run("laptop_disk", "x").orElseThrow();
        assertThat(r.recommendations()).extracting(Recommendation::selfService).containsExactly("disk_cleanup");
        assertThat(r.data()).containsEntry("diskFreePct", 5);
    }

    @Test
    void healthyAccountHasNoCorrection() {
        assertThat(with(HEALTHY_ID, HEALTHY_EP).run("vpn_connectivity", "x").orElseThrow().correction()).isEmpty();
    }

    @Test
    void intentsWithoutDiagnosticsReturnNothing() {
        assertThat(with(HEALTHY_ID, HEALTHY_EP).run("email_issue", "x")).isEmpty();
        assertThat(with(HEALTHY_ID, HEALTHY_EP).run(null, "x")).isEmpty();
    }

    @Test
    void demoPersonaAnanyaHasNoVpnGroupsSoHerVpnTicketBecomesAnAccessRequest() {
        DiagnosticsService real = new DiagnosticsService(new SimulatedIdentityAdapter(), new SimulatedEndpointAdapter(), TAX);
        IdentitySnapshot ananya = new SimulatedIdentityAdapter().lookup("u-emp-6");
        assertThat(ananya.vpnGroups()).isEmpty();
        assertThat(ananya.accountLocked()).isFalse();
        assertThat(real.run("vpn_connectivity", "u-emp-6").orElseThrow().correction())
                .hasValueSatisfying(c -> assertThat(c.toIntent()).isEqualTo("vpn_new_access"));
    }

    @Test
    void simulatedAdaptersAreDeterministicAndRoughlyMatchTheSpecRates() {
        SimulatedIdentityAdapter idp = new SimulatedIdentityAdapter();
        assertThat(idp.lookup("u-e-17")).isEqualTo(idp.lookup("u-e-17"));
        int locked = 0;
        int noGroups = 0;
        int mfa = 0;
        for (int i = 0; i < 4000; i++) {
            IdentitySnapshot s = idp.lookup("u-e-" + i);
            locked += s.accountLocked() ? 1 : 0;
            noGroups += s.vpnGroups().isEmpty() ? 1 : 0;
            mfa += s.mfaEnrolled() ? 1 : 0;
        }
        assertThat(locked / 4000.0).isBetween(0.03, 0.07);
        assertThat(noGroups / 4000.0).isBetween(0.31, 0.39);
        assertThat(mfa / 4000.0).isBetween(0.89, 0.95);
        // fixtures used by other tests
        assertThat(idp.lookup("u-test-3").vpnGroups()).isNotEmpty();
        assertThat(idp.lookup("u-test-3").accountLocked()).isFalse();
        assertThat(idp.lookup("u-test-6").accountLocked()).isTrue();
        EndpointSnapshot worn = new SimulatedEndpointAdapter().lookup("u-test-8");
        assertThat(worn.batteryHealthPct() < 60 || worn.thermalShutdowns7d() >= 3).isTrue();
    }

    @Test
    void vpnGroupNamesComeFromTheProfileLabel() {
        assertThat(IdentityPort.vpnGroupFor("Corporate (standard)")).isEqualTo("vpn-corporate");
        assertThat(IdentityPort.vpnGroupFor("Engineering lab")).isEqualTo("vpn-engineering-lab");
        assertThat(IdentityPort.vpnGroupFor("Partner / contractor")).isEqualTo("vpn-partner-contractor");
    }
}
