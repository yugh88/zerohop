package io.zerohop.triage.workflow;

import io.zerohop.triage.routing.Arm;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = true)
public class ArmConverter implements AttributeConverter<Arm, String> {
    @Override
    public String convertToDatabaseColumn(Arm attribute) {
        return attribute == null ? null : attribute.db();
    }

    @Override
    public Arm convertToEntityAttribute(String dbData) {
        return dbData == null ? null : Arm.fromDb(dbData);
    }
}
