package com.macro.mall.gateway.config;

import lombok.Data;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

import java.util.Date;

@Data
@Document(collection = "gateway_logs") // 可选：指定MongoDB集合名
public class GatewayLog {
    @Id
    private String id;
    private String traceId;
    private String targetServer;
    private String requestPath;
    private String requestMethod;
    private String schema;
    private String requestBody;
    private String responseData;
    private String ip;
    private Date requestTime;
    private Date responseTime;
    private long executeTime;
    private String jsessionId;
    private String token;
    private String tokenPayload;
}
