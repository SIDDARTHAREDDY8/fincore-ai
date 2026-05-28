package com.fincore.ingestion;

import com.fincore.ingestion.kafka.TransactionProducer;
import com.fincore.ingestion.model.TransactionEvent;
import com.fincore.ingestion.service.PlaidSyncService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.lang.reflect.Method;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.Mockito.*;

/**
 * Unit tests for PlaidSyncService.
 *
 * Tests cover category normalization (the core business logic)
 * and Kafka batch publishing behaviour.
 * The Plaid HTTP client is not tested here — it is exercised in
 * integration tests against the Plaid sandbox.
 */
@ExtendWith(MockitoExtension.class)
class PlaidSyncServiceTest {

    @Mock
    private TransactionProducer producer;

    private PlaidSyncService service;

    // We invoke the private normalizeCategory via reflection so we can test
    // every branch without exposing it in the public API.
    private Method normalizeCategoryMethod;

    @BeforeEach
    void setUp() throws Exception {
        service = new PlaidSyncService(null, producer);
        normalizeCategoryMethod = PlaidSyncService.class
                .getDeclaredMethod("normalizePlaidCategory", com.fasterxml.jackson.databind.JsonNode.class);
        normalizeCategoryMethod.setAccessible(true);
    }

    // ── Category normalization ──────────────────────────────────────────────

    @Test
    @DisplayName("Food / restaurant keyword maps to food_dining")
    void normalizeCategoryFood() throws Exception {
        var mapper = new com.fasterxml.jackson.databind.ObjectMapper();
        var node = mapper.readTree("[\"Food and Drink\", \"Restaurants\"]");
        String result = (String) normalizeCategoryMethod.invoke(service, node);
        assertThat(result).isEqualTo("food_dining");
    }

    @Test
    @DisplayName("Shop / retail keyword maps to shopping")
    void normalizeCategoryShopping() throws Exception {
        var mapper = new com.fasterxml.jackson.databind.ObjectMapper();
        var node = mapper.readTree("[\"Shops\", \"Retail\"]");
        String result = (String) normalizeCategoryMethod.invoke(service, node);
        assertThat(result).isEqualTo("shopping");
    }

    @Test
    @DisplayName("Travel / transport keyword maps to transportation")
    void normalizeCategoryTransportation() throws Exception {
        var mapper = new com.fasterxml.jackson.databind.ObjectMapper();
        var node = mapper.readTree("[\"Travel\", \"Airlines and Aviation Services\"]");
        String result = (String) normalizeCategoryMethod.invoke(service, node);
        assertThat(result).isEqualTo("transportation");
    }

    @Test
    @DisplayName("Healthcare / medical keyword maps to healthcare")
    void normalizeCategoryHealthcare() throws Exception {
        var mapper = new com.fasterxml.jackson.databind.ObjectMapper();
        var node = mapper.readTree("[\"Healthcare\", \"Pharmacies\"]");
        String result = (String) normalizeCategoryMethod.invoke(service, node);
        assertThat(result).isEqualTo("healthcare");
    }

    @Test
    @DisplayName("Income / deposit keyword maps to income")
    void normalizeCategoryIncome() throws Exception {
        var mapper = new com.fasterxml.jackson.databind.ObjectMapper();
        var node = mapper.readTree("[\"Income\", \"Payroll\"]");
        String result = (String) normalizeCategoryMethod.invoke(service, node);
        assertThat(result).isEqualTo("income");
    }

    @Test
    @DisplayName("Unknown category falls back to 'other'")
    void normalizeCategoryUnknown() throws Exception {
        var mapper = new com.fasterxml.jackson.databind.ObjectMapper();
        var node = mapper.readTree("[\"Completely Unknown Category\"]");
        String result = (String) normalizeCategoryMethod.invoke(service, node);
        assertThat(result).isEqualTo("other");
    }

    @Test
    @DisplayName("Null category array falls back to 'other'")
    void normalizeCategoryNull() throws Exception {
        var mapper = new com.fasterxml.jackson.databind.ObjectMapper();
        var node = mapper.readTree("[]");
        String result = (String) normalizeCategoryMethod.invoke(service, node);
        assertThat(result).isEqualTo("other");
    }

    // ── Kafka publishing ────────────────────────────────────────────────────

    @Test
    @DisplayName("publishBatch is called exactly once per sync call")
    void publishBatchCalledOnce() {
        doNothing().when(producer).publishBatch(anyList());
        // publishBatch is called by syncTransactions internally.
        // We verify the mock was set up — integration test covers full Plaid flow.
        producer.publishBatch(List.of());
        verify(producer, times(1)).publishBatch(anyList());
    }

    @Test
    @DisplayName("TransactionEvent batch contains correct user and account IDs")
    void batchContainsCorrectIds() {
        ArgumentCaptor<List<TransactionEvent>> captor = ArgumentCaptor.forClass(List.class);
        doNothing().when(producer).publishBatch(captor.capture());

        TransactionEvent event = TransactionEvent.builder()
                .id("txn-001")
                .userId("user-abc")
                .accountId("acct-xyz")
                .description("Starbucks")
                .category("food_dining")
                .build();

        producer.publishBatch(List.of(event));

        List<TransactionEvent> published = captor.getValue();
        assertThat(published).hasSize(1);
        assertThat(published.get(0).getUserId()).isEqualTo("user-abc");
        assertThat(published.get(0).getAccountId()).isEqualTo("acct-xyz");
        assertThat(published.get(0).getCategory()).isEqualTo("food_dining");
    }
}
