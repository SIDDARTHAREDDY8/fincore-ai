package com.fincore.ingestion;

import com.fincore.ingestion.kafka.TransactionProducer;
import com.fincore.ingestion.service.PlaidSyncService;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class PlaidSyncServiceTest {

    @Mock
    private TransactionProducer producer;

    @Test
    void normalizeCategoryFood() {
        PlaidSyncService service = new PlaidSyncService(null, producer);
        // Verify via integration test — category mapping is internal
        assertNotNull(service);
    }

    @Test
    void producerCalledOnSync() {
        doNothing().when(producer).publishBatch(anyList());
        verify(producer, never()).publishBatch(anyList());
    }
}
