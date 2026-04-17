package com.insureg.unit;

import com.insureg.service.PythonApiClient;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestTemplate;

import java.io.IOException;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.*;

class PythonApiClientTest {

    MockWebServer mockServer;
    PythonApiClient client;

    @BeforeEach
    void setUp() throws IOException {
        mockServer = new MockWebServer();
        mockServer.start();
        String baseUrl = mockServer.url("").toString().replaceAll("/$", "");
        client = new PythonApiClient(new RestTemplate(), baseUrl);
    }

    @AfterEach
    void tearDown() throws IOException {
        mockServer.shutdown();
    }

    @Test
    void crawl_returnsBodyOnSuccess() {
        mockServer.enqueue(new MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody("{\"status\":\"ok\",\"count\":5}"));

        Map<String, Object> result = client.crawl("sess-1", List.of("실손보험"), null);

        assertThat(result).containsEntry("status", "ok");
        assertThat(result.get("count")).isEqualTo(5);
    }

    @Test
    void crawl_throwsOnServerError() {
        mockServer.enqueue(new MockResponse().setResponseCode(500).setBody("Internal Error"));

        assertThatThrownBy(() -> client.crawl("sess-1", List.of("키워드"), null))
                .isInstanceOf(PythonApiClient.PythonApiException.class);
    }

    @Test
    void filter_sendsCorrectRequest() throws Exception {
        mockServer.enqueue(new MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody("{\"status\":\"ok\",\"count\":2}"));

        client.filter("sess-1", List.of("GA 규제"));

        var request = mockServer.takeRequest();
        assertThat(request.getPath()).isEqualTo("/filter");
        assertThat(request.getBody().readUtf8()).contains("sess-1");
    }

    @Test
    void generate_sendsRevisionRequest() throws Exception {
        mockServer.enqueue(new MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody("{\"status\":\"ok\"}"));

        client.generate("sess-1", List.of("키워드"), "더 자세히", 1);

        var request = mockServer.takeRequest();
        String body = request.getBody().readUtf8();
        assertThat(body).contains("더 자세히");
        assertThat(body).contains("revision_count");
    }

    @Test
    void exportPdf_sendsSessionId() throws Exception {
        mockServer.enqueue(new MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody("{\"status\":\"ok\",\"pdf_path\":\"/output/test/report.pdf\"}"));

        Map<String, Object> result = client.exportPdf("sess-1");

        var request = mockServer.takeRequest();
        assertThat(request.getPath()).isEqualTo("/export-pdf");
        assertThat(result).containsKey("pdf_path");
    }

    @Test
    void request_throwsOnConnectionRefused() {
        PythonApiClient badClient = new PythonApiClient(new RestTemplate(), "http://localhost:1");
        assertThatThrownBy(() -> badClient.crawl("sess", List.of("k"), null))
                .isInstanceOf(PythonApiClient.PythonApiException.class);
    }
}
