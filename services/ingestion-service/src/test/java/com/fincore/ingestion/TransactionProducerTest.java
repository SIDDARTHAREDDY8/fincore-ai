package com.fincore.ingestion;

import com.fincore.ingestion.kafka.TransactionProducer;
import com.fincore.ingestion.model.TransactionEvent;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.TopicPartition;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.concurrent.CompletableFuture;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

/**
 * Unit tests for TransactionProducer.
 *
 * Verifies that transactions are published to the correct Kafka topics
 * with the correct partition key (transaction ID) and that batch
 * publishing calls the producer once per event.
 */
@ExtendWith(MockitoExtension.class)
class TransactionProducerTest {

    @Mock
    private KafkaTemplate<String, TransactionEvent> kafkaTemplate;

    @InjectMocks
    private TransactionProducer producer;

    private CompletableFuture<SendResult<String, TransactionEvent>> successFuture(String topic, int partition) {
        RecordMetadata meta = new RecordMetadata(
                new TopicPartition(topic, partition), 0L, 0, 0L, 0, 0);
        ProducerRecord<String, TransactionEvent> record =
                new ProducerRecord<>(topic, "key", buildEvent("txn-1"));
        SendResult<String, TransactionEvent> result = new SendResult<>(record, meta);
        return CompletableFuture.completedFuture(result);
    }

    private TransactionEvent buildEvent(String id) {
        return TransactionEvent.builder()
                .id(id)
                .userId("user-001")
                .accountId("acct-001")
                .description("Starbucks")
                .merchantName("Starbucks")
                .category("food_dining")
                .amount(new BigDecimal("8.50"))
                .currency("USD")
                .paymentChannel("in store")
                .transactionDate(LocalDate.of(2026, 5, 15))
                .isPending(false)
                .build();
    }

    // ── publishProcessed ────────────────────────────────────────────────────

    @Test
    @DisplayName("publishProcessed sends to txn.processed topic")
    void publishProcessedUsesCorrectTopic() {
        when(kafkaTemplate.send(eq("txn.processed"), anyString(), any()))
                .thenReturn(successFuture("txn.processed", 0));

        producer.publishProcessed(buildEvent("txn-processed-1"));

        verify(kafkaTemplate, times(1)).send(eq("txn.processed"), anyString(), any());
        verify(kafkaTemplate, never()).send(eq("txn.raw"), anyString(), any());
    }

    @Test
    @DisplayName("publishProcessed uses transaction ID as the Kafka partition key")
    void publishProcessedUsesTransactionIdAsKey() {
        ArgumentCaptor<String> keyCaptor = ArgumentCaptor.forClass(String.class);
        when(kafkaTemplate.send(anyString(), keyCaptor.capture(), any()))
                .thenReturn(successFuture("txn.processed", 0));

        TransactionEvent event = buildEvent("key-test-id-42");
        producer.publishProcessed(event);

        assertThat(keyCaptor.getValue()).isEqualTo("key-test-id-42");
    }

    // ── publishRaw ──────────────────────────────────────────────────────────

    @Test
    @DisplayName("publishRaw sends to txn.raw topic, not txn.processed")
    void publishRawUsesRawTopic() {
        when(kafkaTemplate.send(eq("txn.raw"), anyString(), any()))
                .thenReturn(successFuture("txn.raw", 0));

        producer.publishRaw(buildEvent("raw-txn-1"));

        verify(kafkaTemplate, times(1)).send(eq("txn.raw"), anyString(), any());
        verify(kafkaTemplate, never()).send(eq("txn.processed"), anyString(), any());
    }

    // ── publishBatch ────────────────────────────────────────────────────────

    @Test
    @DisplayName("publishBatch calls publishProcessed once per event")
    void publishBatchCallsProducerForEachEvent() {
        when(kafkaTemplate.send(anyString(), anyString(), any()))
                .thenReturn(successFuture("txn.processed", 0));

        List<TransactionEvent> batch = List.of(
                buildEvent("batch-1"),
                buildEvent("batch-2"),
                buildEvent("batch-3")
        );

        producer.publishBatch(batch);

        // One Kafka send per event
        verify(kafkaTemplate, times(3)).send(eq("txn.processed"), anyString(), any());
    }

    @Test
    @DisplayName("publishBatch with empty list sends nothing to Kafka")
    void publishBatchEmptyListSendsNothing() {
        producer.publishBatch(List.of());
        verifyNoInteractions(kafkaTemplate);
    }
}
