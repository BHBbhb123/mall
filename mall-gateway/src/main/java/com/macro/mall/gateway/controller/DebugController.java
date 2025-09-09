package com.macro.mall.gateway.controller;

import lombok.extern.slf4j.Slf4j;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

import java.time.Duration;
import java.util.HashMap;
import java.util.Map;

/**
 * 调试控制器 - 帮助排查问题
 * Created by macro on 2023/12/05.
 */
@Slf4j
@RestController
@RequestMapping("/gateway/debug")
public class DebugController {

    private final WebClient webClient = WebClient.builder()
            .codecs(configurer -> configurer.defaultCodecs().maxInMemorySize(1024 * 1024))
            .build();

    /**
     * 直接测试后端登录接口
     */
    @PostMapping(value = "/test-login", consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE)
    public Mono<Map<String, Object>> testLogin(@RequestParam String username, @RequestParam String password) {
        String url = "http://localhost:8085/sso/login";
        
        log.info("直接测试后端登录: {} with username={}", url, username);
        
        // 构造表单数据
        String formData = "username=" + username + "&password=" + password;
        
        return webClient.post()
                .uri(url)
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .body(BodyInserters.fromValue(formData))
                .retrieve()
                .toEntity(String.class)
                .timeout(Duration.ofSeconds(10))
                .map(response -> {
                    Map<String, Object> result = new HashMap<>();
                    result.put("status", "SUCCESS");
                    result.put("statusCode", response.getStatusCode().value());
                    result.put("headers", response.getHeaders().toSingleValueMap());
                    result.put("body", response.getBody());
                    result.put("bodyLength", response.getBody() != null ? response.getBody().length() : 0);
                    log.info("后端响应: status={}, bodyLength={}", response.getStatusCode(), 
                        response.getBody() != null ? response.getBody().length() : 0);
                    return result;
                })
                .onErrorResume(throwable -> {
                    Map<String, Object> result = new HashMap<>();
                    result.put("status", "ERROR");
                    result.put("error", throwable.getMessage());
                    log.error("后端请求失败: {}", throwable.getMessage());
                    return Mono.just(result);
                });
    }

    /**
     * 测试简单的GET请求
     */
    @GetMapping("/test-backend-simple")
    public Mono<Map<String, Object>> testBackendSimple() {
        String url = "http://localhost:8085/actuator/health";
        
        log.info("测试简单GET请求: {}", url);
        
        return webClient.get()
                .uri(url)
                .retrieve()
                .toEntity(String.class)
                .timeout(Duration.ofSeconds(5))
                .map(response -> {
                    Map<String, Object> result = new HashMap<>();
                    result.put("status", "SUCCESS");
                    result.put("statusCode", response.getStatusCode().value());
                    result.put("body", response.getBody());
                    return result;
                })
                .onErrorResume(throwable -> {
                    Map<String, Object> result = new HashMap<>();
                    result.put("status", "ERROR");
                    result.put("error", throwable.getMessage());
                    return Mono.just(result);
                });
    }
}
