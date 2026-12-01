package com.ecommerce.promotionservice.service;

import com.ecommerce.promotionservice.client.OrderClient;
import com.ecommerce.promotionservice.client.ProductClient;
import com.ecommerce.promotionservice.client.UserClient;
import com.ecommerce.promotionservice.service.support.ProductCategoryHelper;
import com.ecommerce.promotionservice.service.support.ProvinceNormalizer;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import java.math.BigDecimal;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

@Component
@RequiredArgsConstructor
@Slf4j
public class CampaignVariableEnricher {

    private final UserClient userClient;
    private final OrderClient orderClient;
    private final ProductClient productClient;

    public void enrich(Map<String, Object> variables) {
        if (Boolean.TRUE.equals(variables.get("_enriched"))) {
            return;
        }
        variables.put("_enriched", true);
        resolveUserDbId(variables);

        Object userIdObj = variables.get("userId");
        if (userIdObj == null) {
            return;
        }

        Long userDbId = variables.containsKey("userDbId")
                ? toLong(variables.get("userDbId"))
                : toLong(userIdObj);

        if (userDbId != null) {
            enrichUserProfile(userDbId, variables);
            enrichContactInfo(userDbId, variables);
        }

        enrichOrderContext(variables);
    }

    private void resolveUserDbId(Map<String, Object> variables) {
        String currentUserId = variables.get("userId") != null ? variables.get("userId").toString() : null;
        if (currentUserId != null && currentUserId.contains("-") && !variables.containsKey("keycloakUserId")) {
            variables.put("keycloakUserId", currentUserId);
        }

        if (variables.containsKey("userDbId") && variables.get("userDbId") != null) {
            variables.put("userId", variables.get("userDbId").toString());
            return;
        }

        String userIdStr = variables.get("userId") != null ? variables.get("userId").toString() : null;
        if (userIdStr == null || userIdStr.isBlank()) {
            return;
        }

        Long parsed = toLong(userIdStr);
        if (parsed != null) {
            variables.put("userDbId", parsed);
            return;
        }

        try {
            Map<String, Object> response = userClient.getProfileByKeycloakId(userIdStr);
            Map<String, Object> data = extractData(response);
            if (data != null && data.get("id") != null) {
                Long dbId = toLong(data.get("id"));
                variables.put("userDbId", dbId);
                variables.put("userId", dbId.toString());
                if (data.get("email") != null && !variables.containsKey("email")) {
                    variables.put("email", data.get("email").toString());
                }
                if (data.get("phoneNumber") != null && !variables.containsKey("phone")) {
                    variables.put("phone", data.get("phoneNumber").toString());
                }
                if (data.get("defaultProvince") != null && !variables.containsKey("defaultProvince")) {
                    variables.put("defaultProvince", data.get("defaultProvince").toString());
                }
            }
        } catch (Exception ex) {
            log.warn("Could not resolve keycloak userId to db id: {}", ex.getMessage());
        }
    }

    @SuppressWarnings("unchecked")
    private void enrichUserProfile(Long userDbId, Map<String, Object> variables) {
        try {
            Map<String, Object> aiProfileResponse = userClient.getAiProfile(userDbId);
            Map<String, Object> data = extractData(aiProfileResponse);
            if (data == null) {
                return;
            }
            if (data.get("customerTier") != null) {
                variables.put("memberRank", data.get("customerTier").toString());
            }
        } catch (Exception ex) {
            log.warn("Could not fetch user profile from user-service: {}", ex.getMessage());
        }

        // totalSpending is fetched per-campaign now - see enrichTotalSpending below, called from
        // CampaignTriggerService.startCampaignProcess with that campaign's own daysLookback.
    }

    /**
     * Fetches total spending over the given campaign-specific lookback window and stamps it onto
     * the process variables, overwriting whatever was there before. Called once per campaign
     * (not per event) so multiple campaigns with different daysLookback each get the right number.
     */
    public void enrichTotalSpending(Map<String, Object> variables, int daysLookback) {
        String keycloakUserId = resolveKeycloakUserId(variables);

        if (keycloakUserId == null || !keycloakUserId.contains("-")) {
            log.warn("Cannot fetch total spending: keycloakUserId is missing or invalid: {}", keycloakUserId);
            return;
        }
        try {
            Map<String, Object> spendingRes = orderClient.getTotalSpending(keycloakUserId, daysLookback);
            // order-service wraps a plain BigDecimal in "data" - extractData() expects a nested
            // object and would return the whole envelope instead, so unwrap it directly here.
            BigDecimal spending = spendingRes != null ? toBigDecimal(spendingRes.get("data")) : null;
            if (spending != null) {
                variables.put("totalSpending", spending);
            }
        } catch (Exception ex) {
            log.warn("Could not fetch total spending from order-service: {}", ex.getMessage());
        }
    }

    private String resolveKeycloakUserId(Map<String, Object> variables) {
        Object kcObj = variables.get("keycloakUserId");
        if (kcObj != null && kcObj.toString().contains("-")) {
            return kcObj.toString();
        }
        Object uidObj = variables.get("userId");
        if (uidObj != null && uidObj.toString().contains("-")) {
            variables.put("keycloakUserId", uidObj.toString());
            return uidObj.toString();
        }
        Long userDbId = variables.containsKey("userDbId")
                ? toLong(variables.get("userDbId"))
                : toLong(uidObj);
        if (userDbId != null) {
            enrichContactInfo(userDbId, variables);
            Object resolved = variables.get("keycloakUserId");
            if (resolved != null && resolved.toString().contains("-")) {
                return resolved.toString();
            }
        }
        return null;
    }

    /**
     * Stamps safe defaults for all Condition_* JUEL variables before starting Camunda so that
     * missing upstream data or transient service failures evaluate branches to false (Else)
     * instead of crashing the process with PropertyNotFoundException.
     */
    public void applyConditionDefaults(Map<String, Object> variables) {
        variables.putIfAbsent("memberRank", "");
        variables.putIfAbsent("totalSpending", BigDecimal.ZERO);
        variables.putIfAbsent("churnProbability", 0.0d);
        variables.putIfAbsent("orderCategoryIds", new java.util.ArrayList<Long>());
        variables.putIfAbsent("orderProductIds", new java.util.ArrayList<Long>());
        variables.putIfAbsent("targetProvinceKey", "");
    }

    // resolveUserDbId only backfills email/phone/keycloakUserId when the incoming userId is a
    // Keycloak UUID (it calls getProfileByKeycloakId). Triggers that carry the internal numeric
    // user id instead (e.g. order-events, user-risk-events) skip that branch, so backfill by
    // internal id here whenever any of email, phone, or keycloakUserId is missing.
    private void enrichContactInfo(Long userDbId, Map<String, Object> variables) {
        boolean needsEmail = isBlank(variables.get("email"));
        boolean needsPhone = isBlank(variables.get("phone"));
        boolean needsKeycloakId = isBlank(variables.get("keycloakUserId"));
        boolean needsProvince = variables.get("orderId") == null && isBlank(variables.get("defaultProvince"));
        if (!needsEmail && !needsPhone && !needsKeycloakId && !needsProvince) {
            return;
        }
        try {
            Map<String, Object> response = userClient.getProfileById(userDbId);
            Map<String, Object> data = extractData(response);
            if (data == null) {
                return;
            }
            if (needsEmail && data.get("email") != null) {
                variables.put("email", data.get("email").toString());
            }
            if (needsPhone && data.get("phoneNumber") != null) {
                variables.put("phone", data.get("phoneNumber").toString());
            }
            if (needsKeycloakId && data.get("keycloakUserId") != null) {
                variables.put("keycloakUserId", data.get("keycloakUserId").toString());
            }
            if (data.get("defaultProvince") != null && isBlank(variables.get("defaultProvince"))) {
                variables.put("defaultProvince", data.get("defaultProvince").toString());
            }
        } catch (Exception ex) {
            log.warn("Could not fetch contact info for userDbId {}: {}", userDbId, ex.getMessage());
        }
    }

    private boolean isBlank(Object value) {
        return value == null || value.toString().isBlank();
    }

    @SuppressWarnings("unchecked")
    private void enrichOrderContext(Map<String, Object> variables) {
        Long orderId = toLong(variables.get("orderId"));
        if (orderId == null) {
            deriveProvinceFromShippingAddress(variables);
            return;
        }

        try {
            Map<String, Object> summaryRes = orderClient.getOrderSummary(orderId);
            Map<String, Object> data = extractData(summaryRes);
            if (data == null) {
                return;
            }

            if (data.get("shippingAddress") != null) {
                variables.put("shippingAddress", data.get("shippingAddress").toString());
            }
            if (data.get("totalAmount") != null) {
                variables.put("totalAmount", data.get("totalAmount"));
            }
            if (data.get("finalAmount") != null) {
                variables.put("finalAmount", data.get("finalAmount"));
            } else if (data.get("totalAmount") != null) {
                variables.put("finalAmount", data.get("totalAmount"));
            }
            if (data.get("phoneNumber") != null && !variables.containsKey("phone")) {
                variables.put("phone", data.get("phoneNumber").toString());
            }

            List<Long> productIds = toLongList(data.get("productIds"));
            if (!productIds.isEmpty()) {
                variables.put("orderProductIds", productIds);
                variables.put("containsProduct", productIds.get(0).toString());

                try {
                    Map<String, Object> productsRes = productClient.getBulkProducts(productIds);
                    List<Map<String, Object>> products = extractDataList(productsRes);
                    if (products != null && !products.isEmpty()) {
                        List<Long> categoryIds = ProductCategoryHelper.extractCategoryIds(products);
                        variables.put("orderCategoryIds", categoryIds);
                        if (!categoryIds.isEmpty()) {
                            variables.put("containsCategory", categoryIds.get(0).toString());
                        }
                    }
                } catch (Exception ex) {
                    log.warn("Could not fetch product categories: {}", ex.getMessage());
                }
            }

            deriveProvinceFromShippingAddress(variables);
        } catch (Exception ex) {
            log.warn("Could not fetch order summary: {}", ex.getMessage());
            deriveProvinceFromShippingAddress(variables);
        }
    }

    private void deriveProvinceFromShippingAddress(Map<String, Object> variables) {
        deriveProvinceKey(variables);
        if (variables.containsKey("targetProvince")) {
            return;
        }
        Object location = variables.get("location");
        if (location != null && !location.toString().isBlank()) {
            variables.put("targetProvince", location.toString());
            return;
        }
        Object shipping = variables.get("shippingAddress");
        if (shipping != null && !shipping.toString().isBlank()) {
            String addr = shipping.toString();
            if (addr.contains("Hanoi") || addr.contains("Hà Nội") || addr.contains("HN")) {
                variables.put("targetProvince", "Hanoi");
            } else if (addr.contains("Ho Chi Minh") || addr.contains("Hồ Chí Minh") || addr.contains("HCM")) {
                variables.put("targetProvince", "Ho Chi Minh");
            } else if (addr.contains("Da Nang") || addr.contains("Đà Nẵng") || addr.contains("DN")) {
                variables.put("targetProvince", "Da Nang");
            }
            return;
        }
        Object defaultProvince = variables.get("defaultProvince");
        if (defaultProvince != null && !defaultProvince.toString().isBlank()) {
            variables.put("targetProvince", defaultProvince.toString());
        }
    }

    /**
     * Stamps {@code targetProvinceKey}, the accent/prefix-insensitive province key that compiled
     * Condition_Location branches compare against (see BpmnCompilerService / ProvinceNormalizer),
     * so "Thành phố Hà Nội" picked in the builder matches an address ending in "Hà Nội".
     */
    private void deriveProvinceKey(Map<String, Object> variables) {
        if (variables.get("targetProvinceKey") != null) {
            return;
        }
        String key = "";
        Object explicit = variables.get("targetProvince") != null ? variables.get("targetProvince") : variables.get("location");
        if (explicit != null && !explicit.toString().isBlank()) {
            key = ProvinceNormalizer.normalize(explicit.toString());
        }
        if (key.isEmpty() && variables.get("shippingAddress") != null) {
            key = ProvinceNormalizer.fromAddress(variables.get("shippingAddress").toString());
        }
        if (key.isEmpty() && variables.get("defaultProvince") != null) {
            key = ProvinceNormalizer.normalize(variables.get("defaultProvince").toString());
        }
        variables.put("targetProvinceKey", key);
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> extractData(Map<String, Object> response) {
        if (response == null) {
            return null;
        }
        Object dataObj = response.get("data");
        if (dataObj instanceof Map) {
            return (Map<String, Object>) dataObj;
        }
        return response;
    }

    @SuppressWarnings("unchecked")
    private List<Map<String, Object>> extractDataList(Map<String, Object> response) {
        if (response == null) {
            return List.of();
        }
        Object dataObj = response.get("data");
        if (dataObj instanceof List) {
            return (List<Map<String, Object>>) dataObj;
        }
        return List.of();
    }

    private BigDecimal toBigDecimal(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof BigDecimal bd) {
            return bd;
        }
        if (value instanceof Number n) {
            return BigDecimal.valueOf(n.doubleValue());
        }
        try {
            return new BigDecimal(value.toString());
        } catch (NumberFormatException e) {
            return null;
        }
    }

    private Long toLong(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof Number) {
            return ((Number) value).longValue();
        }
        try {
            return Long.parseLong(value.toString());
        } catch (NumberFormatException e) {
            return null;
        }
    }

    @SuppressWarnings("unchecked")
    private List<Long> toLongList(Object value) {
        if (value instanceof List) {
            return ((List<?>) value).stream()
                    .map(this::toLong)
                    .filter(id -> id != null)
                    .collect(Collectors.toList());
        }
        return List.of();
    }
}
