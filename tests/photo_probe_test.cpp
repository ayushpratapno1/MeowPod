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
}
