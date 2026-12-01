package com.ecommerce.promotionservice.service.support;

import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Extracts category IDs (including ancestor category IDs returned by product-service
 * via {@code categoryPathIds}) from bulk-product response entries so parent-category
 * conditions and voucher restrictions match child-category products as well.
 */
public final class ProductCategoryHelper {

    private ProductCategoryHelper() {
    }

    public static List<Long> extractCategoryIds(List<?> products) {
        if (products == null || products.isEmpty()) {
            return List.of();
        }
        Set<Long> ids = new LinkedHashSet<>();
        for (Object item : products) {
            if (!(item instanceof Map<?, ?> map)) {
                continue;
            }
            Object pathObj = map.get("categoryPathIds");
            if (pathObj instanceof Collection<?> path) {
                for (Object idObj : path) {
                    Long parsed = toLong(idObj);
                    if (parsed != null) {
                        ids.add(parsed);
                    }
                }
            }
            Long direct = toLong(map.get("categoryId"));
            if (direct != null) {
                ids.add(direct);
            }
        }
        return new ArrayList<>(ids);
    }

    private static Long toLong(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof Number n) {
            return n.longValue();
        }
        try {
            return Long.parseLong(value.toString().trim());
        } catch (NumberFormatException e) {
            return null;
        }
    }
}
