package io.zerohop.triage.intake;

import static io.zerohop.triage.support.TestData.TESSA;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;

import io.zerohop.triage.ml.dto.Similarity;
import io.zerohop.triage.support.Fixtures;
import io.zerohop.triage.support.ServiceTestBase;
import io.zerohop.triage.workflow.CreateTicketRequest;
import io.zerohop.triage.workflow.TicketService;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

class DuplicateDetectorTest extends ServiceTestBase {
    @Autowired
    DuplicateDetector detector;
    @Autowired
    TicketService tickets;

    long vpnTicket() {
        classifyAs(Fixtures.vpnConnectivity());
        return tickets.create(person(TESSA), new CreateTicketRequest("AnyConnect keeps dropping", null, null, Map.of("network", "Office"),
                null), null).ticket().id();
    }

    @Test
    void sameEmployeeSameIntentWithinSevenDaysIsOfferedEvenWithLowTextSimilarity() {
        // Short texts about the same issue rarely share words: 0.04 is typical, far below 0.55.
        long id = vpnTicket();
        when(ml.similar(anyString(), any())).thenReturn(List.of(new Similarity(String.valueOf(id), 0.04)));
        assertThat(detector.find(TESSA, "vpn disconnects every few minutes", Fixtures.vpnConnectivity()))
                .singleElement().satisfies(m -> {
                    assertThat(m.ticket().getId()).isEqualTo(id);
                    assertThat(m.sameIntent()).isTrue();
                });
    }

    @Test
    void sameCategoryOtherIntentNeedsTextSimilarity() {
        long id = vpnTicket();
        when(ml.similar(anyString(), any())).thenReturn(List.of(new Similarity(String.valueOf(id), 0.10)));
        assertThat(detector.find(TESSA, "my MFA code is rejected", Fixtures.classification("vpn_mfa", 0.99, 0.9, 4))).isEmpty();
        when(ml.similar(anyString(), any())).thenReturn(List.of(new Similarity(String.valueOf(id), 0.70)));
        assertThat(detector.find(TESSA, "AnyConnect keeps dropping with MFA", Fixtures.classification("vpn_mfa", 0.99, 0.9, 4)))
                .hasSize(1);
    }

    @Test
    void otherCategoryIsNeverOfferedHoweverSimilar() {
        long id = vpnTicket();
        when(ml.similar(anyString(), any())).thenReturn(List.of(new Similarity(String.valueOf(id), 0.95)));
        assertThat(detector.find(TESSA, "laptop slow", Fixtures.laptopSlow())).isEmpty();
    }

    @Test
    void ticketsOlderThanSevenDaysAreNotCandidates() {
        vpnTicket();
        clock.advance(Duration.ofDays(8));
        assertThat(detector.find(TESSA, "vpn drops again", Fixtures.vpnConnectivity())).isEmpty();
    }
}
