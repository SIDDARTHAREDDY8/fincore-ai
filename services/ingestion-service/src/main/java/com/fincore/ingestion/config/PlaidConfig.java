package com.fincore.ingestion.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class PlaidConfig {

    @Value("${plaid.env:sandbox}")
    private String env;

    @Bean
    public WebClient plaidWebClient() {
        String baseUrl = "sandbox".equals(env)
                ? "https://sandbox.plaid.com"
                : "https://production.plaid.com";

        return WebClient.builder()
                .baseUrl(baseUrl)
                .defaultHeader("Content-Type", "application/json")
                .build();
    }
}
