package com.muzammil.quality;

import io.cucumber.junit.Cucumber;
import io.cucumber.junit.CucumberOptions;
import org.junit.runner.RunWith;

@RunWith(Cucumber.class)
@CucumberOptions(features = "classpath:features", glue = "com.muzammil.quality",
        tags = "not @seeded",
        plugin = {"pretty", "json:target/cucumber.json", "junit:target/cucumber.xml",
                "io.qameta.allure.cucumber7jvm.AllureCucumber7Jvm"})
public class RunCucumberTest {}
