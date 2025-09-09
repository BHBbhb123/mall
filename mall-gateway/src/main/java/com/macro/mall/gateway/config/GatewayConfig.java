package com.macro.mall.gateway.config;

import lombok.extern.slf4j.Slf4j;
import org.springframework.cloud.gateway.route.RouteLocator;
import org.springframework.cloud.gateway.route.builder.RouteLocatorBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * 网关路由配置
 * Created by macro on 2023/12/05.
 */
@Slf4j
@Configuration
public class GatewayConfig {

    /**
     * 编程方式配置路由（可选，目前使用yml配置）
     */
    @Bean
    public RouteLocator customRouteLocator(RouteLocatorBuilder builder) {
        log.info("初始化网关路由配置...");
        return builder.routes()
                // 暂时移除OPTIONS路由，让CORS过滤器处理
                .build();
    }
}
