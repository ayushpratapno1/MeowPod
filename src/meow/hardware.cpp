#include "hardware.h"
#include "state.h"

namespace meow {
#if MEOW_COLOR_SIM
Adafruit_ILI9341 tft(&SPI,3,1,-1);
#else
Adafruit_ST7789 tft(&SPI,1,3,0);
#endif
constexpr int SCK_PIN=4,MOSI_PIN=5;
#if MEOW_COLOR_SIM
struct Button{
 int pin; bool raw=true,stable=true; uint32_t changed=0;
 explicit Button(int p):pin(p){}
 void begin(){pinMode(pin,INPUT_PULLUP);}
 bool poll(uint32_t now){bool r=digitalRead(pin);if(r!=raw){raw=r;changed=now;}if(raw!=stable&&now-changed>=30){stable=raw;return !stable;}return false;}
};
Button next(6),play(7),toggle(10);
#endif
void beginSerial(){
#if MEOW_COLOR_SIM
 Serial.setRxBufferSize(4096);
#endif
 Serial.begin(115200);
}
void beginDisplay(){
 SPI.begin(SCK_PIN,-1,MOSI_PIN,1);
#if MEOW_COLOR_SIM
 tft.begin(SPI_HZ);next.begin();play.begin();toggle.begin();
#else
 tft.init(240,280);tft.setSPISpeed(SPI_HZ);
#endif
 tft.setRotation(0);tft.setTextWrap(false);tft.fillScreen(BLACK);
}
ButtonPresses pollButtons(uint32_t now){
#if MEOW_COLOR_SIM
 return {next.poll(now),play.poll(now),toggle.poll(now)};
#else
 (void)now;return {false,false,false};
#endif
}
uint8_t maxArtworkWindow(){return MEOW_COLOR_SIM?4:1;}
const char* helloCapability(){
#if MEOW_COLOR_SIM
 return "V1_RICE_W4";
#else
 return "V1_RICE_W1";
#endif
}

} // namespace meow
