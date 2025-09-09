package com.macro.mall.gateway.controller;

import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

import java.time.Duration;
import java.util.HashMap;
import java.util.Map;

/**
 * 网关测试控制器
 * Created by macro on 2023/12/05.
 */
@Slf4j
@RestController
@RequestMapping("/gateway/test")
public class TestController {

    private final WebClient webClient = WebClient.builder()
            .codecs(configurer -> configurer.defaultCodecs().maxInMemorySize(1024 * 1024))
            .build();

    /**
     * 测试后端服务连通性
     */
    @GetMapping("/backend/{port}")
    public Mono<Map<String, Object>> testBackend(@PathVariable("port") String port) {
        String url = "http://localhost:" + port + "/actuator/health";
        
        log.info("测试后端服务连通性: {}", url);
        
        return webClient.get()
                .uri(url)
                .retrieve()
                .toEntity(String.class)
                .timeout(Duration.ofSeconds(5))
                .map(response -> {
                    Map<String, Object> result = new HashMap<>();
                    result.put("port", port);
                    result.put("status", "UP");
                    result.put("statusCode", response.getStatusCode().value());
                    result.put("body", response.getBody());
                    return result;
                })
                .onErrorResume(throwable -> {
                    Map<String, Object> result = new HashMap<>();
                    result.put("port", port);
                    result.put("status", "DOWN");
                    result.put("error", throwable.getMessage());
                    return Mono.just(result);
                });
    }

    /**
     * 测试所有后端服务
     */
    @GetMapping("/all")
    public Mono<Map<String, Object>> testAllBackends() {
        Map<String, Object> result = new HashMap<>();
        
        return Mono.fromCallable(() -> {
            result.put("timestamp", System.currentTimeMillis());
            result.put("message", "开始测试所有后端服务...");
            return result;
        })
        .flatMap(r -> 
            Mono.zip(
                testBackend("8080"),
                testBackend("8085"), 
                testBackend("8081")
            )
            .map(tuple -> {
                r.put("mall-admin", tuple.getT1());
                r.put("mall-portal", tuple.getT2());
                r.put("mall-search", tuple.getT3());
                return r;
            })
        );
    }

    /**
     * 简单的ping测试
     */
    @GetMapping("/ping")
    public Mono<Map<String, Object>> ping() {
        Map<String, Object> result = new HashMap<>();
        result.put("status", "pong");
        result.put("timestamp", System.currentTimeMillis());
        result.put("gateway", "mall-gateway");
        
        log.info("网关ping测试");
        return Mono.just(result);
    }
}
