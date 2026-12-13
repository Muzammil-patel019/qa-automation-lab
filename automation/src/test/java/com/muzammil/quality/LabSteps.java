package com.muzammil.quality;

import io.cucumber.java.After;
import io.cucumber.java.Before;
import io.cucumber.java.Scenario;
import io.cucumber.java.en.Given;
import io.cucumber.java.en.When;
import io.cucumber.java.en.Then;
import org.openqa.selenium.OutputType;
import org.openqa.selenium.TakesScreenshot;
import org.openqa.selenium.WebDriver;
import java.nio.file.Files;
import java.nio.file.Path;
import static org.junit.Assert.*;

public class LabSteps {
    private WebDriver browser;
    private LabOrderPage lab;
    @Before public void setup() {
        browser = BrowserFactory.create();
        lab = new LabOrderPage(browser);
    }
    @Given("the synthetic laboratory sandbox is open")
    public void open() { lab.open(); }
    @Given("the viewport is mobile")
    public void mobile() { lab.mobile(); }
    @When("I enter patient {string} and accession {string} with test {string}")
    public void enter(String patient, String accession, String test) { lab.enter(patient, accession, test); }
    @When("I submit the laboratory order")
    public void submit() { lab.register(); }
    @Then("the registration result contains {string}")
    public void result(String expected) {
        String actual = lab.result();
        assertTrue("Expected: " + expected + "; actual: " + actual, actual.contains(expected));
    }
    @Then("the {string} field shows a validation error")
    public void error(String field) { assertFalse(lab.fieldError(field).isBlank()); }
    @Then("the registration form remains visible")
    public void visible() { assertTrue(lab.formVisible()); }
    @After public void cleanup(Scenario scenario) {
        if (browser == null) return;
        try {
            if (scenario.isFailed()) {
                byte[] image = ((TakesScreenshot) browser).getScreenshotAs(OutputType.BYTES);
                scenario.attach(image, "image/png", "Failure screenshot");
                Path dir = Path.of("target", "screenshots");
                Files.createDirectories(dir);
                Files.write(dir.resolve(scenario.getName().replaceAll("[^a-zA-Z0-9]+", "-") + ".png"), image);
            }
        } catch (Exception e) {
            scenario.log("Screenshot capture failed: " + e.getClass().getSimpleName());
        } finally {
            browser.quit();
        }
    }
}
