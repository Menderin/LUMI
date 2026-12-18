// LUMI: prueba AUTOMATICA del driver derecho, pines alternativos.
// Cargar con fuente de motores apagada. Arranca 8 s despues de RESET.
#include <Arduino.h>

constexpr uint8_t RPWM = 9, LPWM = 10, R_EN = 11, L_EN = 12;
constexpr uint8_t BOOT = 0, PWM_PRUEBA = 153, CICLOS = 3;
const uint32_t duracion[] = {8000, 500, 2000, 500, 2000};
uint8_t fase = 0, ciclos = 0;
uint32_t inicio = 0;
bool terminado = false;

void parar() {
  digitalWrite(R_EN, LOW);
  digitalWrite(L_EN, LOW);
  analogWrite(RPWM, 0);
  analogWrite(LPWM, 0);
}

void aplicarFase() {
  parar();
  if (fase == 1 || fase == 3) {
    digitalWrite(R_EN, HIGH);
    digitalWrite(L_EN, HIGH);
    analogWrite(fase == 1 ? RPWM : LPWM, PWM_PRUEBA);
    Serial.println(fase == 1 ? "Sentido R: 500 ms" : "Sentido L: 500 ms");
  } else {
    Serial.println("Pausa: 2 segundos");
  }
  inicio = millis();
}

void setup() {
  const uint8_t pines[] = {R_EN, L_EN, RPWM, LPWM};
  for (uint8_t pin : pines) {
    digitalWrite(pin, LOW);
    pinMode(pin, OUTPUT);
  }
  pinMode(BOOT, INPUT_PULLUP);
  parar();
  Serial.begin(115200);
  Serial.println("DERECHO: RPWM=9 LPWM=10 R_EN=11 L_EN=12");
  Serial.println("Inicio en 8 s. BOOT cancela. Tres ciclos al 60%.");
  inicio = millis();
}

void loop() {
  if (terminado) { delay(1); return; }
  if (digitalRead(BOOT) == LOW) {
    parar(); terminado = true;
    Serial.println("Cancelado. RESET para repetir.");
    return;
  }
  if (uint32_t(millis() - inicio) < duracion[fase]) return;
  if (fase == 4) {
    ciclos++;
    if (ciclos >= CICLOS) {
      parar(); terminado = true;
      Serial.println("Prueba terminada: salidas deshabilitadas.");
      return;
    }
    fase = 1;
  } else {
    fase++;
  }
  aplicarFase();
}
