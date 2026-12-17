// Mantener 0 para compilar desde Arduino IDE sin potencia.
#ifndef LUMI_ENABLE_POWER
#define LUMI_ENABLE_POWER 0
#endif
#ifndef LUMI_MAX_DUTY
#define LUMI_MAX_DUTY 1000
#endif
#include <Arduino.h>
#include <esp_system.h>
#include <esp_arduino_version.h>
#include "control_l2.hpp"

constexpr uint8_t PWM_PINS[]={17,16,9,18};
constexpr uint8_t EN_PINS[]={15,7,11,12};
lumi::Core control(1,LUMI_MAX_DUTY);
char rx[121]; size_t used=0; bool overflow=false, pwm_ok=false;
int previous[2]={-9999,-9999};
uint32_t report_at=0;

void pwm(unsigned ch,int duty) {
#if ESP_ARDUINO_VERSION_MAJOR >= 4
  ledcWrite(PWM_PINS[ch],(abs(duty)*255)/1000);
#elif ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(PWM_PINS[ch],(abs(duty)*255)/1000);
#else
  ledcWrite(ch,(abs(duty)*255)/1000);
#endif
}
void outputs(unsigned side,int value) {
  if(!LUMI_ENABLE_POWER || !pwm_ok) value=0;
  if(previous[side]==value) return;
  unsigned a=side*2;
  if(!value || lumi::sign(value)!=lumi::sign(previous[side])) {
    digitalWrite(EN_PINS[a],LOW); digitalWrite(EN_PINS[a+1],LOW);
    if(pwm_ok) { pwm(a,0); pwm(a+1,0); }
  }
  if(value) {
    pwm(value>0?a+1:a,0);
    digitalWrite(EN_PINS[a],HIGH); digitalWrite(EN_PINS[a+1],HIGH);
    pwm(value>0?a:a+1,value);
  }
  previous[side]=value;
}
void setup() {
  for(auto p:EN_PINS) { digitalWrite(p,LOW); pinMode(p,OUTPUT); }
  for(auto p:PWM_PINS) { digitalWrite(p,LOW); pinMode(p,OUTPUT); }
  pinMode(0,INPUT_PULLUP);
  pwm_ok=true;
  for(unsigned i=0;i<4;i++) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
    pwm_ok=ledcAttach(PWM_PINS[i],1000,8)&&pwm_ok;
#else
    pwm_ok=(ledcSetup(i,1000,8)>0)&&pwm_ok;
    ledcAttachPin(PWM_PINS[i],i);
#endif
  }
  control.boot=esp_random(); if(!control.boot) control.boot=1;
  control.tick_at=millis();
  if(!pwm_ok) control.stop(millis(),"pwm_init");
  outputs(0,0); outputs(1,0);
  Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(5); // No bloquear el watchdog por telemetria USB.
#endif
}
void loop() {
  uint32_t now=millis(); control.tick(now);
  if(digitalRead(0)==LOW || !pwm_ok) {
    control.stop(now,pwm_ok?"boot":"pwm_init"); used=0; overflow=false;
    for(unsigned i=0;i<256 && Serial.available();i++) Serial.read();
  } else {
    for(unsigned i=0;i<256 && Serial.available();i++) {
      char c=Serial.read();
      if(c=='\r') continue;
      if(c=='\n') {
        if(!overflow) { rx[used]=0; control.accept(rx,now); }
        used=0; overflow=false;
      } else if(used<120 && !overflow) rx[used++]=c;
      else { overflow=true; control.stop(now,"trama_larga"); }
    }
  }
  control.tick(now);
  outputs(0,control.left.applied); outputs(1,control.right.applied);
  if(uint32_t(now-report_at)>=50) {
    report_at=now;
    Serial.printf("{\"v\":2,\"boot\":%lu,\"seq\":%lu,\"uptime_ms\":%lu,\"armed\":%s,\"dry_run\":%s,\"max_duty\":%d,\"left\":%d,\"right\":%d,\"applied_left\":%d,\"applied_right\":%d,\"fault\":\"%s\"}\n",
      (unsigned long)control.boot,(unsigned long)control.seq,(unsigned long)now,
      control.armed?"true":"false",LUMI_ENABLE_POWER?"false":"true",control.limit,
      control.left.target,control.right.target,previous[0],previous[1],control.fault);
  }
  delay(1);
}
