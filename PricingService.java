import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpServer;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public class PricingService {

    private static final int PORT = 8080;
    private static final String CONTEXT_PATH = "/ws/pricing";

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(new InetSocketAddress("0.0.0.0", PORT), 0);
        server.createContext(CONTEXT_PATH, new SoapPricingHandler());
        server.setExecutor(null);
        server.start();

        System.out.println("============================================================");
        System.out.println(" [OK] Java SOAP Pricing Service is LIVE!");
        System.out.println("      SOAP Endpoint : http://localhost:" + PORT + CONTEXT_PATH);
        System.out.println("      WSDL Contract : http://localhost:" + PORT + CONTEXT_PATH + "?wsdl");
        System.out.println("============================================================");
    }

    public static double calculatePrice(int days, double dailyRate, double distanceKm, boolean deliveryRequested) {
        if (days < 1) {
            days = 1;
        }
        double basePrice = days * dailyRate;
        double discount = (days >= 7) ? basePrice * 0.10 : 0.0;
        double deliveryFee = (deliveryRequested && distanceKm > 0) ? (distanceKm * 1.5) : 0.0;
        double subtotal = (basePrice - discount) + deliveryFee;
        double tax = subtotal * 0.19;
        return Math.round((subtotal + tax) * 100.0) / 100.0;
    }

    static class SoapPricingHandler implements HttpHandler {

        @Override
        public void handle(HttpExchange exchange) throws IOException {
            exchange.getResponseHeaders().add("Access-Control-Allow-Origin", "*");
            exchange.getResponseHeaders().add("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
            exchange.getResponseHeaders().add("Access-Control-Allow-Headers", "Content-Type, SOAPAction");

            String method = exchange.getRequestMethod();

            if ("OPTIONS".equalsIgnoreCase(method)) {
                exchange.sendResponseHeaders(204, -1);
                exchange.close();
                return;
            }

            if ("GET".equalsIgnoreCase(method)) {
                sendXmlResponse(exchange, 200, buildWsdlDocument());
                return;
            }

            if ("POST".equalsIgnoreCase(method)) {
                try {
                    String requestBody = readStream(exchange.getRequestBody());
                    Document doc = parseXmlSafely(requestBody);

                    int days = Integer.parseInt(getTagValue(doc, "days", "1"));
                    double dailyRate = Double.parseDouble(getTagValue(doc, "dailyRate", "90.0"));
                    double distanceKm = Double.parseDouble(getTagValue(doc, "distanceKm", "0.0"));
                    boolean deliveryRequested = Boolean.parseBoolean(getTagValue(doc, "deliveryRequested", "false"));

                    double totalPrice = calculatePrice(days, dailyRate, distanceKm, deliveryRequested);
                    String formattedTotal = String.format(Locale.US, "%.2f", totalPrice);

                    System.out.printf(
                            Locale.US,
                            "[SOAP] calculatePrice(days=%d, rate=%.2f, dist=%.2fkm, delivery=%b) => %s TND%n",
                            days, dailyRate, distanceKm, deliveryRequested, formattedTotal
                    );

                    sendXmlResponse(exchange, 200, buildSoapSuccessResponse(formattedTotal));
                } catch (Exception ex) {
                    System.err.println("[SOAP ERROR] " + ex.getMessage());
                    sendXmlResponse(exchange, 500, buildSoapFaultResponse("Client", "Invalid SOAP XML request: " + ex.getMessage()));
                }
                return;
            }

            sendXmlResponse(exchange, 405, buildSoapFaultResponse("Client", "Unsupported HTTP method: " + method));
        }

        private Document parseXmlSafely(String xml) throws Exception {
            DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
            factory.setNamespaceAware(true);
            factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
            DocumentBuilder builder = factory.newDocumentBuilder();
            return builder.parse(new ByteArrayInputStream(xml.getBytes(StandardCharsets.UTF_8)));
        }

        private String getTagValue(Document doc, String localTagName, String defaultValue) {
            NodeList nodes = doc.getElementsByTagNameNS("*", localTagName);
            if (nodes.getLength() > 0 && nodes.item(0).getTextContent() != null) {
                return nodes.item(0).getTextContent().trim();
            }
            return defaultValue;
        }

        private String readStream(InputStream is) throws IOException {
            return new String(is.readAllBytes(), StandardCharsets.UTF_8);
        }

        private void sendXmlResponse(HttpExchange exchange, int statusCode, String xmlBody) throws IOException {
            byte[] bytes = xmlBody.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set("Content-Type", "text/xml; charset=utf-8");
            exchange.sendResponseHeaders(statusCode, bytes.length);
            try (OutputStream os = exchange.getResponseBody()) {
                os.write(bytes);
            }
        }

        private String buildSoapSuccessResponse(String formattedTotal) {
            return "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
                    + "<S:Envelope xmlns:S=\"http://schemas.xmlsoap.org/soap/envelope/\">\n"
                    + "   <S:Body>\n"
                    + "      <ns2:calculatePriceResponse xmlns:ns2=\"http://soap.carrental.com/\">\n"
                    + "         <totalPrice>" + formattedTotal + "</totalPrice>\n"
                    + "      </ns2:calculatePriceResponse>\n"
                    + "   </S:Body>\n"
                    + "</S:Envelope>\n";
        }

        private String buildSoapFaultResponse(String faultCode, String faultString) {
            String safeMsg = faultString.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;");
            return "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
                    + "<S:Envelope xmlns:S=\"http://schemas.xmlsoap.org/soap/envelope/\">\n"
                    + "   <S:Body>\n"
                    + "      <S:Fault>\n"
                    + "         <faultcode>" + faultCode + "</faultcode>\n"
                    + "         <faultstring>" + safeMsg + "</faultstring>\n"
                    + "      </S:Fault>\n"
                    + "   </S:Body>\n"
                    + "</S:Envelope>\n";
        }

        private String buildWsdlDocument() {
            return "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
                    + "<definitions xmlns=\"http://schemas.xmlsoap.org/wsdl/\"\n"
                    + "             xmlns:soap=\"http://schemas.xmlsoap.org/wsdl/soap/\"\n"
                    + "             xmlns:tns=\"http://soap.carrental.com/\"\n"
                    + "             xmlns:xsd=\"http://www.w3.org/2001/XMLSchema\"\n"
                    + "             targetNamespace=\"http://soap.carrental.com/\"\n"
                    + "             name=\"PricingService\">\n"
                    + "  <message name=\"calculatePriceRequest\">\n"
                    + "    <part name=\"days\" type=\"xsd:int\"/>\n"
                    + "    <part name=\"dailyRate\" type=\"xsd:double\"/>\n"
                    + "    <part name=\"distanceKm\" type=\"xsd:double\"/>\n"
                    + "    <part name=\"deliveryRequested\" type=\"xsd:boolean\"/>\n"
                    + "  </message>\n"
                    + "  <message name=\"calculatePriceResponse\">\n"
                    + "    <part name=\"totalPrice\" type=\"xsd:double\"/>\n"
                    + "  </message>\n"
                    + "  <portType name=\"PricingServicePortType\">\n"
                    + "    <operation name=\"calculatePrice\">\n"
                    + "      <input message=\"tns:calculatePriceRequest\"/>\n"
                    + "      <output message=\"tns:calculatePriceResponse\"/>\n"
                    + "    </operation>\n"
                    + "  </portType>\n"
                    + "  <binding name=\"PricingServiceSoapBinding\" type=\"tns:PricingServicePortType\">\n"
                    + "    <soap:binding style=\"rpc\" transport=\"http://schemas.xmlsoap.org/soap/http\"/>\n"
                    + "    <operation name=\"calculatePrice\">\n"
                    + "      <soap:operation soapAction=\"calculatePrice\"/>\n"
                    + "      <input><soap:body use=\"literal\" namespace=\"http://soap.carrental.com/\"/></input>\n"
                    + "      <output><soap:body use=\"literal\" namespace=\"http://soap.carrental.com/\"/></output>\n"
                    + "    </operation>\n"
                    + "  </binding>\n"
                    + "  <service name=\"PricingService\">\n"
                    + "    <port name=\"PricingServicePort\" binding=\"tns:PricingServiceSoapBinding\">\n"
                    + "      <soap:address location=\"http://localhost:8080/ws/pricing\"/>\n"
                    + "    </port>\n"
                    + "  </service>\n"
                    + "</definitions>\n";
        }
    }
}
