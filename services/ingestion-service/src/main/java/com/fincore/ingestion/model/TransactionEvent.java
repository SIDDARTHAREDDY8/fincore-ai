package com.fincore.ingestion.model;

import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;
import java.time.LocalDate;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class TransactionEvent {
    private String id;
    private String accountId;
    private String userId;
    private String plaidTransactionId;
    private BigDecimal amount;
    private String currency;
    private String description;
    private String merchantName;
    private String category;
    private String paymentChannel;

    @JsonFormat(pattern = "yyyy-MM-dd")
    private LocalDate transactionDate;

    private boolean isPending;
}
