package com.muzammil.quality;

import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.Dimension;
import org.openqa.selenium.support.ui.ExpectedConditions;
import org.openqa.selenium.support.ui.Select;
import org.openqa.selenium.support.ui.WebDriverWait;
import java.time.Duration;

final class LabOrderPage {
    private final WebDriver driver;
    private final WebDriverWait wait;
    LabOrderPage(WebDriver driver) {
        this.driver = driver;
        this.wait = new WebDriverWait(driver, Duration.ofSeconds(12));
    }
    void open() {
        driver.get(System.getProperty("baseUrl", "http://127.0.0.1:4173") + "/#sandbox");
        wait.until(ExpectedConditions.visibilityOfElementLocated(By.id("order-form")));
    }
    void enter(String patient, String accession, String test) {
        var name = driver.findElement(By.id("patient"));
        name.clear(); name.sendKeys(patient);
        var number = driver.findElement(By.id("accession"));
        number.clear(); number.sendKeys(accession);
        new Select(driver.findElement(By.id("test"))).selectByValue(test);
    }
    void register() {
        wait.until(ExpectedConditions.elementToBeClickable(By.id("register"))).click();
    }
    String result() {
        wait.until(d -> !d.findElement(By.id("order-result")).getText().equals("Awaiting registration"));
        return driver.findElement(By.id("order-result")).getText();
    }
    String fieldError(String field) {
        return wait.until(d -> {
            String error = d.findElement(By.id(field + "-error")).getText();
            return error.isBlank() ? null : error;
        });
    }
    void mobile() { driver.manage().window().setSize(new Dimension(393, 852)); }
    boolean formVisible() { return driver.findElement(By.id("order-form")).isDisplayed(); }
}
