package com.macro.mall.gateway.log;

import reactor.core.publisher.Mono;

public interface AccessLogService {
    Mono<GatewayLog> saveAccessLog(GatewayLog gatewayLog);
}
