#include <Arduino.h>

// GPIO del chip, no posiciones del conector.
constexpr uint8_t IRPWM=17, ILPWM=16, IREN=15, ILEN=7;
constexpr uint8_t DRPWM=9, DLPWM=10, DREN=11, DLEN=12;
constexpr bool INVERTIR_I=false, INVERTIR_D=false;
constexpr int PWM=153; // 60%; NO limita corriente.
constexpr uint32_t PULSO_MS=500, REPOSO_MS=200;
bool activo=false;
uint32_t inicio=0, ultimaParada=0;

void lado(uint8_t rp, uint8_t lp, uint8_t re, uint8_t le, int valor) {
  digitalWrite(re, LOW); digitalWrite(le, LOW);
  analogWrite(rp, 0); analogWrite(lp, 0);
  if (valor) {
    digitalWrite(re, HIGH); digitalWrite(le, HIGH);
    analogWrite(valor>0 ? rp : lp, abs(valor));
  }
}

void parar() {
  lado(IRPWM, ILPWM, IREN, ILEN, 0);
  lado(DRPWM, DLPWM, DREN, DLEN, 0);
  if (activo) ultimaParada=millis();
  activo=false;
}

void limpiarBuffer() {
  while (Serial.available()) Serial.read();
}

void mover(int i, int d) {
  if (activo || uint32_t(millis()-ultimaParada)<REPOSO_MS) {
    Serial.println("Orden descartada: espera a terminar el pulso y 200 ms.");
    return;
  }
  if (INVERTIR_I) i=-i;
  if (INVERTIR_D) d=-d;
  lado(IRPWM, ILPWM, IREN, ILEN, i);
  lado(DRPWM, DLPWM, DREN, DLEN, d);
  inicio=millis(); activo=true;
  Serial.print("Consigna PWM I="); Serial.print(i);
  Serial.print(" D="); Serial.println(d);
}

void setup() {
  const uint8_t pines[]={IRPWM,ILPWM,IREN,ILEN,DRPWM,DLPWM,DREN,DLEN};
  for (uint8_t pin:pines) { digitalWrite(pin,LOW); pinMode(pin,OUTPUT); }
  pinMode(0, INPUT_PULLUP);
  parar(); ultimaParada=millis();
  Serial.begin(115200);
  Serial.println("W/S avanzar/atras | A/D curvas | Q/E giro sobre eje");
  Serial.println("Espacio=giro derecha | X=parar | C=parar y limpiar buffer");
  Serial.println("1/2 izquierdo adelante/atras | 3/4 derecho adelante/atras");
  Serial.println("Cada envio: 500 ms. BOOT cancela. No arranque automatico.");
}

void loop() {
  if (digitalRead(0)==LOW) {
    parar(); limpiarBuffer(); return;
  }
  if (activo && uint32_t(millis()-inicio)>=PULSO_MS) {
    parar(); limpiarBuffer();
    Serial.println("Pulso terminado. Detenido.");
  }
  if (!Serial.available()) return;
  char c=Serial.read();
  switch (c) {
    case '1': mover(PWM,0); break;
    case '2': mover(-PWM,0); break;
    case '3': mover(0,PWM); break;
    case '4': mover(0,-PWM); break;
    case 'w': case 'W': mover(PWM,PWM); break;
    case 's': case 'S': mover(-PWM,-PWM); break;
    case 'a': case 'A': mover(0,PWM); break;
    case 'd': case 'D': mover(PWM,0); break;
    case 'q': case 'Q': mover(-PWM,PWM); break;
    case 'e': case 'E': case ' ': mover(PWM,-PWM); break;
    case 'x': case 'X': case 'c': case 'C':
      parar(); limpiarBuffer(); Serial.println("Parado. Buffer descartado."); break;
    case '\r': case '\n': break;
    default: parar(); limpiarBuffer(); Serial.println("Orden invalida: parado."); break;
  }
}
