package com.insureg;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;

@SpringBootApplication
@EnableAsync
public class InsuranceRegAgentApplication {
    public static void main(String[] args) {
        SpringApplication.run(InsuranceRegAgentApplication.class, args);
    }
}
