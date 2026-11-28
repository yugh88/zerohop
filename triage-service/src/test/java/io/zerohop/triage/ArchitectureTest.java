package io.zerohop.triage;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.core.importer.ImportOption;
import io.zerohop.triage.analytics.Stats;
import io.zerohop.triage.approvals.SodPolicy;
import io.zerohop.triage.workflow.SlaPolicy;
import io.zerohop.triage.workflow.StateMachine;
import org.junit.jupiter.api.Test;
import org.springframework.web.bind.annotation.RestController;

/** Bounded-context rules from docs/08 section 2. */
class ArchitectureTest {
    static final JavaClasses CLASSES = new ClassFileImporter().withImportOption(ImportOption.Predefined.DO_NOT_INCLUDE_TESTS)
            .importPackages("io.zerohop.triage");

    @Test
    void routingDependsOnlyOnTaxonomyAndMlDtos() {
        classes().that().resideInAPackage("..triage.routing..")
                .should().onlyDependOnClassesThat().resideInAnyPackage("java..", "..triage.routing..", "..triage.taxonomy..", "..triage.ml.dto..")
                .check(CLASSES);
    }

    @Test
    void controllersLiveOnlyInControllerClasses() {
        classes().that().areAnnotatedWith(RestController.class).should().haveSimpleNameEndingWith("Controller").check(CLASSES);
        classes().that().haveSimpleNameEndingWith("Controller").should().beAnnotatedWith(RestController.class).check(CLASSES);
    }

    @Test
    void noPackageDependsOnSeed() {
        noClasses().that().resideOutsideOfPackage("..triage.seed..").should().dependOnClassesThat().resideInAPackage("..triage.seed..")
                .check(CLASSES);
    }

    @Test
    void domainPackagesNeverImportConfig() {
        noClasses().that().resideOutsideOfPackages("..triage.config..").and().doNotHaveSimpleName("TriageApplication")
                .should().dependOnClassesThat().resideInAPackage("..triage.config..").check(CLASSES);
    }

    @Test
    void pureLogicHasNoSpringDependencies() {
        classes().that().belongToAnyOf(StateMachine.class, SlaPolicy.class, Stats.class, SodPolicy.class)
                .should().onlyDependOnClassesThat().resideOutsideOfPackage("org.springframework..").check(CLASSES);
    }

    @Test
    void nothingButClockConfigReadsTheSystemClock() {
        noClasses().that().resideOutsideOfPackage("..triage.config..")
                .should().callMethod(java.time.Instant.class, "now")
                .orShould().callMethod(java.time.Clock.class, "systemUTC")
                .orShould().callMethod(java.time.Clock.class, "systemDefaultZone")
                .check(CLASSES);
    }
}
