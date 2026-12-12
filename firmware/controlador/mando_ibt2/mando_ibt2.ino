#include <Arduino.h>

// IZQUIERDO: grupo anterior. DERECHO: grupo nuevo que funciono.
constexpr uint8_t IRPWM=17, ILPWM=16, IREN=15, ILEN=7;
constexpr uint8_t DRPWM=9, DLPWM=10, DREN=11, DLEN=12;
constexpr bool INVERTIR_IZQUIERDO=false, INVERTIR_DERECHO=false;
constexpr int PWM=153;  // 60% de 255; NO limita corriente.
constexpr uint32_t CADUCIDAD_MS=250, REPOSO_MS=200, MAX_MOVIMIENTO_MS=5000;
int ultimoI=0, ultimoD=0;
uint32_t ultimoComando=0, paradaDesde=0, moviendoDesde=0;
bool bloqueado=false;

void lado(uint8_t rp, uint8_t lp, uint8_t re, uint8_t le, int valor) {
  if (!valor) { digitalWrite(re,LOW); digitalWrite(le,LOW); }
  analogWrite(rp,0); analogWrite(lp,0);
  if (valor) {
    digitalWrite(re,HIGH); digitalWrite(le,HIGH);
    analogWrite(valor>0 ? rp : lp, abs(valor));
  }
}

void parar() {
  lado(IRPWM,ILPWM,IREN,ILEN,0);
  lado(DRPWM,DLPWM,DREN,DLEN,0);
  if (ultimoI || ultimoD) paradaDesde=millis();
  ultimoI=0; ultimoD=0;
}

void mover(int i, int d) {
  if (bloqueado) return;
  if (INVERTIR_IZQUIERDO) i=-i;
  if (INVERTIR_DERECHO) d=-d;
  if (ultimoI*i<0 || ultimoD*d<0) { parar(); return; }
  if (!ultimoI && !ultimoD) {
    if (uint32_t(millis()-paradaDesde)<REPOSO_MS) return;
    moviendoDesde=millis();
  }
  if (i!=ultimoI) lado(IRPWM,ILPWM,IREN,ILEN,i);
  if (d!=ultimoD) lado(DRPWM,DLPWM,DREN,DLEN,d);
  ultimoI=i; ultimoD=d; ultimoComando=millis();
}

void setup() {
  const uint8_t pines[]={IRPWM,ILPWM,IREN,ILEN,DRPWM,DLPWM,DREN,DLEN};
  for (uint8_t pin:pines) { digitalWrite(pin,LOW); pinMode(pin,OUTPUT); }
  pinMode(0,INPUT_PULLUP);
  parar(); paradaDesde=millis();
  Serial.begin(115200);
  Serial.println("Banco IBT-2: W A S D, R giro derecha, L giro izquierda, X parar.");
}

void loop() {
  uint32_t ahora=millis();
  if (digitalRead(0)==LOW) {
    parar(); bloqueado=true;
    while (Serial.available()) Serial.read();
    return;
  }
  if ((ultimoI || ultimoD) && uint32_t(ahora-ultimoComando)>=CADUCIDAD_MS) parar();
  if ((ultimoI || ultimoD) && uint32_t(ahora-moviendoDesde)>=MAX_MOVIMIENTO_MS) {
    parar(); bloqueado=true;
    Serial.println("Limite de 5 s. X para permitir otro ensayo.");
  }
  // Un byte por iteracion, sin colas de movimientos pendientes.
  if (!Serial.available()) return;
  char c=Serial.read();
  switch(c) {
    case 'w': case 'W': mover(PWM,PWM); break;
    case 's': case 'S': mover(-PWM,-PWM); break;
    case 'a': case 'A': mover(0,PWM); break;
    case 'd': case 'D': mover(PWM,0); break;
    case 'r': case 'R': mover(PWM,-PWM); break;
    case 'l': case 'L': mover(-PWM,PWM); break;
    case 'x': case 'X': parar(); bloqueado=false; break;
    case '\r': case '\n': break; // Nunca convertir fin de linea en movimiento.
    default: parar(); break;
  }
}
