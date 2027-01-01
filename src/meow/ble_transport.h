#pragma once
#include "MeowLink.h"
#include <NimBLEDevice.h>
#include <atomic>
#include <esp_system.h>
#include <freertos/stream_buffer.h>

// Included only by the MeowLink transport translation unit.
namespace meow { namespace ble {
static const char* serviceId="3d31ca00-14ba-4c65-93ef-a8b045eda109";
static constexpr uint16_t none=0xffff;
static std::atomic<uint16_t> peer{none};
static std::atomic<bool> closed{false}, ready{false};
static StreamBufferHandle_t rx;
static SemaphoreHandle_t ack;
static NimBLECharacteristic* tx;
static uint32_t pin;

// One unacknowledged V1 frame: magic, header, payload and CRC.
static constexpr size_t rxCapacity=2+6+MeowLink::MAX_PAYLOAD+4;
static size_t available(){return rx ? xStreamBufferBytesAvailable(rx) : 0;}
static size_t receive(uint8_t* bytes,size_t capacity){
 return rx && ready && !closed ? xStreamBufferReceive(rx,bytes,capacity,0) : 0;
}

class Server : public NimBLEServerCallbacks {
 void onConnect(NimBLEServer* server,NimBLEConnInfo& info) override {
  uint16_t expected=none;
  if(!peer.compare_exchange_strong(expected,info.getConnHandle()))
   server->disconnect(info.getConnHandle());
 }
 void onDisconnect(NimBLEServer*,NimBLEConnInfo& info,int) override {
  if(peer==info.getConnHandle()){
   ready=false;
   xSemaphoreGive(ack);
   closed=true; // Publish only after waking any pending indication.
  }
 }
 uint32_t onPassKeyDisplay() override {
  Serial.printf("BLE pairing PIN: %06lu\n",(unsigned long)pin);
  return pin;
 }
};
class Channel : public NimBLECharacteristicCallbacks {
 void onSubscribe(NimBLECharacteristic*,NimBLEConnInfo& info,uint16_t mode) override {
  if(peer==info.getConnHandle())ready=(mode&2)!=0;
 }
 void onWrite(NimBLECharacteristic* c,NimBLEConnInfo& info) override {
  if(closed||peer!=info.getConnHandle())return;
  auto bytes=c->getValue();
  // A zero-wait stream send may enqueue a prefix. Reserve room for the
  // entire fragment first. Only the NimBLE callback writes to this buffer.
  if(!ready||!info.isEncrypted()||!info.isAuthenticated()||!bytes.size()||
     bytes.size()>xStreamBufferSpacesAvailable(rx)||
     xStreamBufferSend(rx,bytes.data(),bytes.size(),0)!=bytes.size()){
   ready=false;
   NimBLEDevice::getServer()->disconnect(info.getConnHandle());
  }
 }
 void onStatus(NimBLECharacteristic*,int status) override {
  if(!ready||closed)return;
  if(status!=BLE_HS_EDONE && status!=0)ready=false;
  xSemaphoreGive(ack);
 }
};
static void restart(){
 xStreamBufferReset(rx);
 xSemaphoreTake(ack,0);
 peer=none;
 closed=false;
 pin=esp_random()%1000000;
 NimBLEDevice::setSecurityPasskey(pin);
 Serial.printf("BLE pairing PIN: %06lu\n",(unsigned long)pin);
 if(!NimBLEDevice::startAdvertising())Serial.println("BLE advertising failed");
}
static bool ended(){return closed.load();}
static void disconnectPeer(){
 const uint16_t id=peer;
 ready=false;
 if(id!=none&&!closed)NimBLEDevice::getServer()->disconnect(id);
}
static void begin(){
 rx=xStreamBufferCreate(rxCapacity,1);
 ack=xSemaphoreCreateBinary();
 if(!rx||!ack||!NimBLEDevice::init("MeowPod")){
  if(rx){vStreamBufferDelete(rx);rx=nullptr;}
  if(ack){vSemaphoreDelete(ack);ack=nullptr;}
  Serial.println("BLE unavailable");
  return;
 }
 NimBLEDevice::setSecurityIOCap(BLE_HS_IO_DISPLAY_ONLY);
 NimBLEDevice::setSecurityAuth(false,true,true);
 static Server callbacks;
 static Channel channel;
 auto server=NimBLEDevice::createServer();
 server->setCallbacks(&callbacks,false);
 auto service=server->createService(serviceId);
 auto writes=service->createCharacteristic("3d31ca01-14ba-4c65-93ef-a8b045eda109",
     NIMBLE_PROPERTY::WRITE|NIMBLE_PROPERTY::WRITE_ENC|NIMBLE_PROPERTY::WRITE_AUTHEN);
 tx=service->createCharacteristic("3d31ca02-14ba-4c65-93ef-a8b045eda109",NIMBLE_PROPERTY::INDICATE);
 writes->setCallbacks(&channel);
 tx->setCallbacks(&channel);
 server->start();
 NimBLEDevice::getAdvertising()->addServiceUUID(serviceId);
 restart();
}
static void send(const uint8_t* data,size_t n){
 if(!ready||closed)return;
 const uint16_t id=peer;
 auto info=NimBLEDevice::getServer()->getPeerInfoByHandle(id);
 if(!info.isEncrypted()||!info.isAuthenticated())return;
 const size_t limit=info.getMTU()>23 ? info.getMTU()-3 : 20;
 const uint32_t started=millis();
 while(n && ready && !closed){
  size_t count=n<limit?n:limit;
  const uint32_t elapsed=millis()-started;
  if(elapsed>=1500||!tx->indicate(data,count,id)||
     !xSemaphoreTake(ack,pdMS_TO_TICKS(1500-elapsed))||!ready){
   disconnectPeer();
   return;
  }
  data+=count;
  n-=count;
 }
}
} }
