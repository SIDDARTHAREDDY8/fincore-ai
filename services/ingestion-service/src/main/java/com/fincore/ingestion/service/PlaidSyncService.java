package com.fincore.ingestion.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fincore.ingestion.kafka.TransactionProducer;
import com.fincore.ingestion.model.TransactionEvent;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@Slf4j
@Service
@RequiredArgsConstructor
public class PlaidSyncService {

    private final WebClient plaidWebClient;
    private final TransactionProducer producer;

    @Value("${plaid.client-id:}")
    private String clientId;

    @Value("${plaid.secret:}")
    private String secret;

    public int syncTransactions(String accessToken, String accountId, String userId) {
        try {
            LocalDate endDate = LocalDate.now();
            LocalDate startDate = endDate.minusDays(30);

            Map<String, Object> requestBody = Map.of(
                    "client_id", clientId,
                    "secret", secret,
                    "access_token", accessToken,
                    "start_date", startDate.toString(),
                    "end_date", endDate.toString()
            );

            JsonNode response = plaidWebClient.post()
                    .uri("/transactions/get")
                    .bodyValue(requestBody)
                    .retrieve()
                    .bodyToMono(JsonNode.class)
                    .block();

            if (response == null || !response.has("transactions")) {
                log.warn("No transactions returned for account {}", accountId);
                return 0;
            }

            List<TransactionEvent> events = new ArrayList<>();
            for (JsonNode txn : response.get("transactions")) {
                TransactionEvent event = TransactionEvent.builder()
                        .id(UUID.randomUUID().toString())
                        .accountId(accountId)
                        .userId(userId)
                        .plaidTransactionId(txn.path("transaction_id").asText())
                        .amount(new BigDecimal(txn.path("amount").asText("0")))
                        .currency(txn.path("iso_currency_code").asText("USD"))
                        .description(txn.path("name").asText())
                        .merchantName(txn.path("merchant_name").asText(null))
                        .category(normalizePlaidCategory(txn.path("category")))
                        .paymentChannel(txn.path("payment_channel").asText("other"))
                        .transactionDate(LocalDate.parse(txn.path("date").asText(LocalDate.now().toString())))
                        .isPending(txn.path("pending").asBoolean(false))
                        .build();
                events.add(event);
            }

            producer.publishBatch(events);
            log.info("Synced and published {} transactions for account {}", events.size(), accountId);
            return events.size();

        } catch (Exception e) {
            log.error("Plaid sync failed for account {}: {}", accountId, e.getMessage());
            throw new RuntimeException("Plaid sync failed: " + e.getMessage(), e);
        }
    }

    private String normalizePlaidCategory(JsonNode categories) {
        if (categories == null || categories.isEmpty()) return "other";
        String primary = categories.get(0).asText("").toLowerCase();
        if (primary.contains("food") || primary.contains("restaurant")) return "food_dining";
        if (primary.contains("shop") || primary.contains("retail")) return "shopping";
        if (primary.contains("travel") || primary.contains("transport")) return "transportation";
        if (primary.contains("entertainment")) return "entertainment";
        if (primary.contains("utilities") || primary.contains("service")) return "utilities";
        if (primary.contains("health") || primary.contains("medical")) return "healthcare";
        if (primary.contains("income") || primary.contains("deposit")) return "income";
        if (primary.contains("transfer")) return "transfer";
        return "other";
    }
}
