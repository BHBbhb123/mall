package com.macro.mall.gateway.log;

// 添加 Lombok 的日志注解
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
@Slf4j  // 自动创建 log 实例，无需手动初始化
public class AccessLogServiceImpl implements AccessLogService {

    @Autowired
    private AccessLogRepository accessLogRepository;

    @Override
    public Mono<GatewayLog> saveAccessLog(GatewayLog gatewayLog) {
        return accessLogRepository.insert(gatewayLog)
                .doOnSuccess(result -> log.info("Successfully saved access log: "))
                .doOnError(error -> log.error("Error saving access log", error));
    }
}
