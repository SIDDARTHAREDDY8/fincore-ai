package com.fincore.ingestion.kafka;

import com.fincore.ingestion.model.TransactionEvent;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.concurrent.CompletableFuture;

@Slf4j
@Service
@RequiredArgsConstructor
public class TransactionProducer {

    private static final String RAW_TOPIC = "txn.raw";
    private static final String PROCESSED_TOPIC = "txn.processed";

    private final KafkaTemplate<String, TransactionEvent> kafkaTemplate;

    public void publishRaw(TransactionEvent event) {
        CompletableFuture<SendResult<String, TransactionEvent>> future =
                kafkaTemplate.send(RAW_TOPIC, event.getId(), event);

        future.whenComplete((result, ex) -> {
            if (ex != null) {
                log.error("Failed to publish raw transaction {}: {}", event.getId(), ex.getMessage());
            } else {
                log.debug("Published raw transaction {} to offset {}", event.getId(),
                        result.getRecordMetadata().offset());
            }
        });
    }

    public void publishProcessed(TransactionEvent event) {
        CompletableFuture<SendResult<String, TransactionEvent>> future =
                kafkaTemplate.send(PROCESSED_TOPIC, event.getId(), event);

        future.whenComplete((result, ex) -> {
            if (ex != null) {
                log.error("Failed to publish processed transaction {}: {}", event.getId(), ex.getMessage());
            } else {
                log.debug("Published processed transaction {} to partition {}",
                        event.getId(), result.getRecordMetadata().partition());
            }
        });
    }

    public void publishBatch(List<TransactionEvent> events) {
        events.forEach(this::publishProcessed);
        log.info("Published batch of {} transactions to {}", events.size(), PROCESSED_TOPIC);
    }
}
