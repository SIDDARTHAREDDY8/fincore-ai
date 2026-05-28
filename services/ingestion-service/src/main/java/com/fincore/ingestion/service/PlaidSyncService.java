package com.fincore.ingestion.service;

import com.fincore.ingestion.kafka.TransactionProducer;
import com.fincore.ingestion.model.TransactionEvent;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import com.plaid.client.request.PlaidApi;
import com.plaid.client.model.*;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

@Slf4j
@Service
@RequiredArgsConstructor
public class PlaidSyncService {

    private final PlaidApi plaidClient;
    private final TransactionProducer producer;

    public int syncTransactions(String accessToken, String accountId, String userId) throws Exception {
        LocalDate endDate = LocalDate.now();
        LocalDate startDate = endDate.minusDays(30);

        TransactionsGetRequest request = new TransactionsGetRequest()
                .accessToken(accessToken)
                .startDate(startDate)
                .endDate(endDate);

        TransactionsGetResponse response = plaidClient.transactionsGet(request).execute().body();

        if (response == null || response.getTransactions() == null) {
            log.warn("No transactions returned for account {}", accountId);
            return 0;
        }

        List<TransactionEvent> events = new ArrayList<>();
        for (Transaction txn : response.getTransactions()) {
            TransactionEvent event = TransactionEvent.builder()
                    .id(UUID.randomUUID().toString())
                    .accountId(accountId)
                    .userId(userId)
                    .plaidTransactionId(txn.getTransactionId())
                    .amount(BigDecimal.valueOf(txn.getAmount()))
                    .currency(txn.getIsoCurrencyCode() != null ? txn.getIsoCurrencyCode() : "USD")
                    .description(txn.getName())
                    .merchantName(txn.getMerchantName())
                    .category(normalizeCategory(txn.getCategory()))
                    .paymentChannel(txn.getPaymentChannel() != null ? txn.getPaymentChannel().getValue() : "other")
                    .transactionDate(txn.getDate())
                    .isPending(Boolean.TRUE.equals(txn.getPending()))
                    .build();

            events.add(event);
        }

        producer.publishBatch(events);
        log.info("Synced and published {} transactions for account {}", events.size(), accountId);
        return events.size();
    }

    private String normalizeCategory(List<String> plaidCategories) {
        if (plaidCategories == null || plaidCategories.isEmpty()) return "other";

        String primary = plaidCategories.get(0).toLowerCase();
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
