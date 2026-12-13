package com.muzammil.quality;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.Test;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import static org.junit.Assert.*;

public class ApiContractTest {
    private final HttpClient client = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(10)).build();
    private final ObjectMapper json = new ObjectMapper();
    private final String base = System.getProperty("baseUrl", "http://127.0.0.1:4173");
    private static final String VALID = "{\"patient\":\"Demo Alex\",\"accession\":\"LAB-0042\",\"test\":\"CBC\"}";
    private JsonNode get(String action, int status) throws Exception { return call(action, null, false, status); }
    private JsonNode post(String action, String body, boolean token, int status) throws Exception { return call(action, body, token, status); }
    private JsonNode call(String action, String body, boolean token, int expected) throws Exception {
        var builder = HttpRequest.newBuilder(URI.create(base + "/api/lab?action=" + action)).timeout(Duration.ofSeconds(15));
        if (body == null) builder.GET();
        else builder.header("Content-Type", "application/json").POST(HttpRequest.BodyPublishers.ofString(body));
        if (token) builder.header("Authorization", "Bearer synthetic-recruiter-demo");
        var response = client.send(builder.build(), HttpResponse.BodyHandlers.ofString());
        assertEquals("HTTP status for " + action + ": " + response.body(), expected, response.statusCode());
        assertTrue(response.headers().firstValue("content-type").orElse("").contains("application/json"));
        return json.readTree(response.body());
    }
    @Test public void health() throws Exception { var result=get("health",200);assertEquals("ok",result.path("status").asText());assertFalse(result.path("persistence").asBoolean(true)); }
    @Test public void catalog() throws Exception { var result=get("catalog",200);assertEquals(3,result.path("tests").size());assertEquals("CBC",result.path("tests").get(0).path("code").asText()); }
    @Test public void authorization() throws Exception { assertEquals("UNAUTHORIZED",post("order",VALID,false,401).path("error").asText()); }
    @Test public void validOrder() throws Exception { var order=post("order",VALID,true,201).path("order");assertEquals("LAB-0042",order.path("accession").asText());assertEquals("Registered",order.path("status").asText());assertTrue(order.path("synthetic").asBoolean()); }
    @Test public void invalidFields() throws Exception { assertEquals(3,post("order","{\"patient\":\"\",\"accession\":\"\",\"test\":\"\"}",true,422).path("errors").size()); }
    @Test public void duplicate() throws Exception { assertEquals("DUPLICATE_ACCESSION",post("order",VALID.replace("LAB-0042","LAB-0001"),true,409).path("error").asText()); }
    @Test public void forbiddenApproval() throws Exception { assertEquals("FORBIDDEN",post("approve","{\"role\":\"Reception\",\"status\":\"Completed\"}",true,403).path("error").asText()); }
    @Test public void invalidTransition() throws Exception { assertEquals("INVALID_TRANSITION",post("approve","{\"role\":\"Reviewer\",\"status\":\"Registered\"}",true,409).path("error").asText()); }
    @Test public void validApproval() throws Exception { assertEquals("Approved",post("approve","{\"role\":\"Reviewer\",\"status\":\"Completed\"}",true,200).path("status").asText()); }
}
