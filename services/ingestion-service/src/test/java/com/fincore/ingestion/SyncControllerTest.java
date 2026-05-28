package com.fincore.ingestion;

import com.fincore.ingestion.controller.SyncController;
import com.fincore.ingestion.service.PlaidSyncService;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

/**
 * Slice tests for SyncController.
 *
 * Uses @WebMvcTest so Spring only loads the web layer — no Kafka,
 * no DB, no Plaid client. PlaidSyncService is mocked.
 *
 * Tests verify: request validation, success response shape, error
 * handling, and the health endpoint.
 */
@WebMvcTest(SyncController.class)
class SyncControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @MockBean
    private PlaidSyncService plaidSyncService;

    // ── POST /sync/transactions ─────────────────────────────────────────────

    @Test
    @DisplayName("Valid sync request returns 200 with synced count and topic name")
    void validRequestReturnsSyncedCount() throws Exception {
        when(plaidSyncService.syncTransactions(
                eq("access-sandbox-abc"),
                eq("acct-001"),
                eq("user-001")
        )).thenReturn(15);

        mockMvc.perform(post("/sync/transactions")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                        "access_token": "access-sandbox-abc",
                        "account_id":   "acct-001",
                        "user_id":      "user-001"
                    }
                """))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.synced").value(15))
                .andExpect(jsonPath("$.status").value("published_to_kafka"))
                .andExpect(jsonPath("$.topic").value("txn.processed"));
    }

    @Test
    @DisplayName("Missing access_token returns 400 Bad Request")
    void missingAccessTokenReturnsBadRequest() throws Exception {
        mockMvc.perform(post("/sync/transactions")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                        "account_id": "acct-001",
                        "user_id":    "user-001"
                    }
                """))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.error").exists());
    }

    @Test
    @DisplayName("Missing account_id returns 400 Bad Request")
    void missingAccountIdReturnsBadRequest() throws Exception {
        mockMvc.perform(post("/sync/transactions")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                        "access_token": "access-sandbox-abc",
                        "user_id":      "user-001"
                    }
                """))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.error").exists());
    }

    @Test
    @DisplayName("Plaid service exception returns 500 with error message")
    void serviceExceptionReturns500() throws Exception {
        when(plaidSyncService.syncTransactions(anyString(), anyString(), anyString()))
                .thenThrow(new RuntimeException("Plaid API unavailable"));

        mockMvc.perform(post("/sync/transactions")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                        "access_token": "bad-token",
                        "account_id":   "acct-001",
                        "user_id":      "user-001"
                    }
                """))
                .andExpect(status().isInternalServerError())
                .andExpect(jsonPath("$.error").exists());
    }

    // ── GET /sync/health ────────────────────────────────────────────────────

    @Test
    @DisplayName("Health endpoint returns 200 with service name")
    void healthReturnsOk() throws Exception {
        mockMvc.perform(get("/sync/health"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("ok"))
                .andExpect(jsonPath("$.service").value("ingestion-service"));
    }
}
