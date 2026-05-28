package com.fincore.ingestion.controller;

import com.fincore.ingestion.service.PlaidSyncService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

@Slf4j
@RestController
@RequestMapping("/sync")
@RequiredArgsConstructor
public class SyncController {

    private final PlaidSyncService plaidSyncService;

    @PostMapping("/transactions")
    public ResponseEntity<Map<String, Object>> syncTransactions(
            @RequestBody Map<String, String> payload) {

        String accessToken = payload.get("access_token");
        String accountId = payload.get("account_id");
        String userId = payload.get("user_id");

        if (accessToken == null || accountId == null || userId == null) {
            return ResponseEntity.badRequest()
                    .body(Map.of("error", "access_token, account_id, and user_id are required"));
        }

        try {
            int count = plaidSyncService.syncTransactions(accessToken, accountId, userId);
            return ResponseEntity.ok(Map.of(
                    "synced", count,
                    "status", "published_to_kafka",
                    "topic", "txn.processed"
            ));
        } catch (Exception e) {
            log.error("Sync failed for account {}: {}", accountId, e.getMessage());
            return ResponseEntity.internalServerError()
                    .body(Map.of("error", "Sync failed: " + e.getMessage()));
        }
    }

    @GetMapping("/health")
    public ResponseEntity<Map<String, String>> health() {
        return ResponseEntity.ok(Map.of("status", "ok", "service", "ingestion-service"));
    }
}
