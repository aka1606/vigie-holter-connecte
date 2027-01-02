// Holter connecte - Arduino (The Things Uno)
// - lit l'ECG sur A0 a 360 Hz et l'envoie a la Pi : "E,<valeur>"
// - recoit les ordres de la Pi : "TX,<o0>,<o1>,<o2>,<o3>,<o4>,<o5>" -> trame LoRa de 6 octets (port 1)
//   (type, FC, FC min, FC max, etat, version des seuils) ; l'ancien ordre "TX,<bpm>,<code>,<version>"
//   donne encore une trame de 3 octets
// - recoit les seuils de TTN (port 2) et les transmet a la Pi : "DL,<bas>,<haut>"
// - lignes "# ..." : messages d'etat pour la Pi
// - join TTN au demarrage, puis nouvel essai toutes les 60 s tant qu'il echoue
// Version bloquante : pendant un envoi LoRa (~6-7 s) ou un join, l'ECG est interrompu.

#include <TheThingsNetwork.h>
#include "secrets.h"   // APP_EUI et APP_KEY, hors du depot git

#define loraSerial Serial1
#define piSerial   Serial
#define freqPlan   TTN_FP_EU868

const unsigned long PERIODE_US = 2778;   // 360 Hz
const uint8_t PORT_POULS  = 1;           // uplink : resume du pouls (6 octets)
const uint8_t PORT_SEUILS = 2;           // downlink : seuil bas, seuil haut
const unsigned long REESSAI_JOIN_MS = 60000UL;  // join rate : nouvel essai toutes les 60 s

TheThingsNetwork ttn(loraSerial, piSerial, freqPlan);

unsigned long t0;
bool connecte = false;
unsigned long dernierJoin = 0;           // millis() du dernier essai de join
char ligne[32];
uint8_t n = 0;

// Downlink recu de TTN -> on previent la Pi
void recevoirMessage(const byte *payload, size_t length, port_t port) {
  if (port == PORT_SEUILS && length >= 2) {
    piSerial.print("DL,");
    piSerial.print(payload[0]);
    piSerial.print(",");
    piSerial.println(payload[1]);
  } else {
    piSerial.print("# downlink ignore, port ");
    piSerial.println(port);
  }
}

bool rejoindre() {
  // provision + join sans setClass : l'ancien firmware du RN2483 refuse "mac set class a",
  // ce qui faisait renvoyer false a ttn.join(appEui, appKey) alors que le join avait reussi
  dernierJoin = millis();
  connecte = ttn.provision(APP_EUI, APP_KEY) && ttn.join(0);   // un essai ; loop() relance si besoin
  if (connecte) {
    // TTN annonce un Rx1 Delay de 5 s : on l'impose au module pour ne pas rater les downlinks
    ttn.setRX1Delay(5000);
    piSerial.println("# JOIN ok");
    ttn.showStatus();                          // diagnostic : delais RX apres le join
  } else {
    piSerial.print("# JOIN echec, nouvel essai dans ");
    piSerial.print(REESSAI_JOIN_MS / 1000);
    piSerial.println(" s");
  }
  return connecte;
}

// Ordre de la Pi -> envoi LoRa (bloque quelques secondes). La Pi fournit deja les octets.
void envoyer(const byte *payload, size_t taille) {
  if (!connecte) {
    // le join est relance par loop() a intervalle fixe : on ne bloque pas l'ECG a chaque ordre
    piSerial.println("# TX ignore : pas encore connecte a TTN");
    return;
  }
  piSerial.println("# TX debut");
  int r = ttn.sendBytes(payload, taille, PORT_POULS);
  piSerial.print("# TX fin ");
  piSerial.println(r);
  t0 = micros();   // on repart proprement apres le blocage
}

void traiterLigne() {
  int v[6] = { 0, 0, 0, 0, 0, 0 };
  int lus = sscanf(ligne, "TX,%d,%d,%d,%d,%d,%d", &v[0], &v[1], &v[2], &v[3], &v[4], &v[5]);
  if (lus == 6 || lus == 3 || lus == 2) {          // 6 octets, ou ancien format (bpm, code[, version])
    byte payload[6];
    size_t taille = (lus == 6) ? 6 : 3;
    for (size_t i = 0; i < taille; i++) payload[i] = (byte)constrain(v[i], 0, 255);
    envoyer(payload, taille);
  }
}

void setup() {
  loraSerial.begin(57600);
  piSerial.begin(115200);
  while (!piSerial) {}
  ttn.onMessage(recevoirMessage);
  rejoindre();
  t0 = micros();
}

void loop() {
  // 0. Pas connecte a TTN : nouvel essai de join toutes les REESSAI_JOIN_MS (bloque quelques secondes)
  if (!connecte && millis() - dernierJoin >= REESSAI_JOIN_MS) {
    rejoindre();
    t0 = micros();   // on repart proprement apres le blocage
  }

  // 1. ECG a 360 Hz
  if (micros() - t0 >= PERIODE_US) {
    t0 += PERIODE_US;
    piSerial.print("E,");
    piSerial.println(analogRead(A0));
  }

  // 2. Ordres de la Pi, caractere par caractere
  while (piSerial.available()) {
    char c = piSerial.read();
    if (c == '\n' || c == '\r') {
      if (n > 0) { ligne[n] = '\0'; traiterLigne(); n = 0; }
    } else if (n < sizeof(ligne) - 1) {
      ligne[n++] = c;
    }
  }
}
