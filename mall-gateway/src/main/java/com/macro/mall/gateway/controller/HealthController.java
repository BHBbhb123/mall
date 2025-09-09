package com.macro.mall.gateway.controller;

import lombok.extern.slf4j.Slf4j;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

import java.util.HashMap;
import java.util.Map;

/**
 * 网关健康检查控制器
 * Created by macro on 2023/12/05.
 */
@Slf4j
@RestController
@RequestMapping("/gateway")
public class HealthController {

    @GetMapping("/health")
    public Mono<Map<String, Object>> health() {
        Map<String, Object> result = new HashMap<>();
        result.put("status", "UP");
        result.put("message", "网关服务正常运行");
        result.put("timestamp", System.currentTimeMillis());
        
        log.info("网关健康检查被调用");
        return Mono.just(result);
    }

    @GetMapping("/routes")
    public Mono<Map<String, Object>> routes() {
        Map<String, Object> result = new HashMap<>();
        result.put("routes", new String[]{
            "/admin/** -> mall-admin:8080", 
            "/app/** -> mall-portal:8085", 
            "/search/** -> mall-search:8081"
        });
        result.put("message", "当前路由配置");
        
        log.info("网关路由信息被查询");
        return Mono.just(result);
    }
}
