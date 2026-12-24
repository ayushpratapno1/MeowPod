#include "../src/meow/photo_store.h"
#include "../src/meow/state.h"
#include <cassert>
#include "../src/meow/photo_probe.h"

int main() {
    using namespace photo_probe;
    static Buffers buffers;
    static uint16_t stripe[RowPixels * StripeRows];
    static_assert(RowCount % StripeRows == 0, "Incomplete last stripe");
    static_assert((sizeof(buffers.current) + Chunk - 1) / Chunk == 66, "Packet count");
    for (size_t i = 0; i < Pixels; ++i) {
        buffers.current[i] = uint16_t(i);
        buffers.incoming[i] = uint16_t(~i);
    }
    for (size_t y = 0; y < RowCount; y += StripeRows) {
        assert(expand(buffers.current, y, stripe));
        for (size_t i = 0; i < RowPixels * StripeRows; ++i) {
            size_t expected = ((y + i / RowPixels) / 2) * Width + (i % RowPixels) / 2;
            assert(stripe[i] == expected);
        }
    }
    assert(!expand(buffers.current, RowCount - StripeRows + 1, stripe));
    assert(!expand(buffers.current, size_t(-1), stripe));
    assert(expand(buffers.incoming, 0, stripe));
    assert(stripe[0] == 65535 && buffers.current[0] == 0);
    static meow::PhotoStore store;
    const auto src = reinterpret_cast<const uint8_t*>(buffers.current);
    const size_t bytes = sizeof(buffers.current);
    const auto crc = MeowLink::crc32(src, bytes);
    auto transfer = [&](uint32_t id, uint32_t expected) {
        assert(store.begin(id, bytes, expected, 0));
        assert(!store.begin(id + 1, bytes, expected, 1));
        for (size_t i=0; i<bytes; i+=Chunk) {
            size_t count = bytes-i < Chunk ? bytes-i : Chunk;
            assert(!store.append(id+1, i, src+i, count, 1));
            assert(!store.append(id, i+2, src+i, count, 1));
            assert(!store.append(id, i, src+i, count-1, 1));
            assert(store.append(id, i, src+i, count, 2));
        }
        assert(!store.append(id, bytes, src, 2, 3));
        return store.finish(id);
    };
    assert(!store.begin(0,bytes,crc,0));
    assert(!store.begin(1,bytes+2,crc,0));
    assert(transfer(1,crc));
    assert(!store.begin(1,bytes,crc,0));
    assert(!transfer(2,crc^1));
    assert(store.active==1 && !memcmp(store.front(),src,bytes));
    assert(store.begin(3,bytes,crc,0));
    assert(store.append(3,0,src,Chunk,1));
    assert(!store.finish(3));
    assert(store.begin(4,bytes,crc,0));
    assert(store.append(4,0,src,Chunk,1));
    store.abort();
    assert(store.active==1 && !store.pending);
    for (auto value : store.back()) assert(value==0);
    buffers.current[0]=0xffff;
    assert(transfer(5,MeowLink::crc32(src,bytes)));
    assert(store.front()[0]==0xffff && store.active==5);
    store.clear();
    assert(!store.active && !store.pending);
    for (auto value : store.front()) assert(value==0);
    for (auto value : store.back()) assert(value==0);
    meow::AppState app;meow::HostState host;meow::UiFlags ui;
    app.mode=meow::Photo;app.hasPhoto=true;
    host.active=host.hasTrack=host.playing=host.firstPlaybackPending=true;
    meow::firstPlaybackView(app,host,ui,1);
    assert(app.mode==meow::Photo);
    meow::DisplayRevision rev;
    assert(rev.observe(app)&&rev.view==2&&rev.available);
}
