package com.ecommerce.promotionservice.delegate;

import com.ecommerce.promotionservice.client.NotificationClient;
import com.ecommerce.promotionservice.dto.SendNotificationRequest;
import com.ecommerce.promotionservice.service.IdempotencyGuardService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.camunda.bpm.engine.delegate.DelegateExecution;
import org.camunda.bpm.engine.delegate.JavaDelegate;
import org.springframework.stereotype.Component;

import java.util.HashMap;
import java.util.Map;
import java.util.Set;

/**
 * Camunda service-task delegate for the "Action_Send_Email" campaign node — the
 * only
 * notification channel the campaign builder currently supports
 * (SMS/Zalo/App-Push were
 * removed: there was never a way to create those nodes from the frontend, so
 * the channel
 * variants were unreachable dead code).
 */
@Component("sendEmailDelegate")
@RequiredArgsConstructor
@Slf4j
public class SendEmailDelegate implements JavaDelegate {

    private static final Set<String> SKIP_TEMPLATE_VARS = Set.of(
            "campaignWorkflowJson", "actionType", "templateId", "rawContent");

    private final NotificationClient notificationClient;
    private final IdempotencyGuardService idempotencyGuard;

    @Override
    public void execute(DelegateExecution execution) throws Exception {
        // Guards against duplicate email send on Camunda job retry.
        String idempotencyKey = execution.getProcessInstanceId() + ":" + execution.getCurrentActivityId();
        if (idempotencyGuard.alreadyExecuted(idempotencyKey)) {
            log.info("[SendEmail] Already sent for {} - skipping duplicate on retry.", idempotencyKey);
            execution.setVariable("notificationSent", true);
            return;
        }

        String userId = getStr(execution, "userId");
        String email = getStr(execution, "email");
        String templateId = getStr(execution, "templateId").trim();
        String rawContent = getStr(execution, "rawContent");

        if ("promotion_voucher_template".equals(templateId)) {
            Object voucherIssued = execution.getVariable("voucherIssued");
            String voucherCode = getStr(execution, "voucherCode").trim();
            if (Boolean.FALSE.equals(voucherIssued) || voucherCode.isBlank()) {
                log.warn("[SendEmail] Skipping promotion_voucher_template for user {} because no voucher was issued (e.g. budget exhausted).",
                        userId);
                execution.setVariable("notificationSent", false);
                return;
            }
        }

        Map<String, String> templateVariables = collectTemplateVariables(execution);

        Long orderId = null;
        Object orderIdVar = execution.getVariable("orderId");
        if (orderIdVar != null) {
            try {
                orderId = Long.parseLong(orderIdVar.toString());
            } catch (NumberFormatException ignored) {
                // optional
            }
        }

        log.info("[SendEmail] userId={} email={} templateId={}",
                userId, email, templateId.isBlank() ? "(raw)" : templateId);

        SendNotificationRequest.SendNotificationRequestBuilder requestBuilder = SendNotificationRequest.builder()
                .userId(userId)
                .email(email)
                .orderId(orderId)
                .eventType("Action_Send_Email")
                .templateVariables(templateVariables);

        if (!templateId.isBlank()) {
            requestBuilder.templateId(templateId);
        } else {
            requestBuilder.subject("Thông báo khuyến mãi từ ArecoX!");
            requestBuilder.content(rawContent);
        }

        try {
            notificationClient.sendNotification(requestBuilder.build());
            idempotencyGuard.markExecuted(idempotencyKey, "SEND_EMAIL");
            execution.setVariable("notificationSent", true);
            log.info("[SendEmail] Sent via notification-service to user {}", userId);
        } catch (Exception ex) {
            log.error("[SendEmail] Failed to send notification: {}", ex.getMessage());
            execution.setVariable("notificationSent", false);
        }
    }

    private Map<String, String> collectTemplateVariables(DelegateExecution execution) {
        Map<String, String> variables = new HashMap<>();
        for (String name : execution.getVariableNames()) {
            if (SKIP_TEMPLATE_VARS.contains(name)) {
                continue;
            }
            Object value = execution.getVariable(name);
            if (value != null) {
                variables.put(name, value.toString());
            }
        }
        return variables;
    }

    private String getStr(DelegateExecution e, String key) {
        Object v = e.getVariable(key);
        return v != null ? v.toString() : "";
    }
}
