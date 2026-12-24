#ifdef MEOW_PHOTO_PROBE
#include <Arduino.h>
#include <esp_heap_caps.h>
#include "display.h"
#include "photo_store.h"

namespace meow {
void printPhotoProbe() {
    using namespace photo_probe;
    static_assert(W == RowPixels && H == RowCount, "Check display geometry");
    auto& buffers = photo.frames;
    // Touch both buffers and consume their contents to measure real linked BSS.
    for (size_t i = 0; i < Pixels; ++i) {
        buffers.current[i] = uint16_t(i);
        buffers.incoming[i] = uint16_t(~i);
    }
    const uint32_t start = micros();
    const uint32_t crc = MeowLink::crc32(
        reinterpret_cast<const uint8_t*>(buffers.incoming), sizeof(buffers.incoming));
    const uint32_t crcUs = micros() - start;
    // Sample one pixel per stripe. No LCD writes or changes to the artwork cache.
    auto volatile expandStripe = &expand;
    volatile uint32_t sum = 0;
    const uint32_t drawStart = micros();
    for (size_t y = 0; y < RowCount; y += StripeRows) {
        expandStripe(buffers.current, y, stripe);
        sum += stripe[0];
    }
    const uint32_t scaleUs = micros() - drawStart;
    memset(&buffers,0,sizeof(buffers));
    Serial.printf("[photo_probe] bytes=%u heap=%u min=%u largest=%u stack_min=%u crc_us=%u scale_us=%u crc=%08x sum=%u\r\n",
        unsigned(sizeof(buffers)), unsigned(ESP.getFreeHeap()), unsigned(ESP.getMinFreeHeap()),
        unsigned(heap_caps_get_largest_free_block(MALLOC_CAP_8BIT)),
        unsigned(uxTaskGetStackHighWaterMark(nullptr)), unsigned(crcUs), unsigned(scaleUs),
        unsigned(crc), unsigned(sum));
}
}
#endif
