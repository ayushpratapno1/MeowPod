#pragma once
#include <stdint.h>
#include <stddef.h>
#include "MeowLink.h"

// Shared geometry for the boot benchmark and live photo renderer.
namespace photo_probe {
constexpr size_t Width = 120, Height = 140, Pixels = Width * Height;
constexpr size_t RowPixels = 2 * Width;
constexpr size_t RowCount = 2 * Height;
constexpr size_t StripeRows = 8;
constexpr size_t Chunk = MeowLink::MAX_PAYLOAD - 8; // transfer id and offset
static_assert(Chunk == 512, "Recheck wire budget when framing changes");

struct Buffers {
    uint16_t current[Pixels];
    uint16_t incoming[Pixels]; // scratch only, to allow rollback
};
static_assert(sizeof(Buffers) == 67200, "Review peak static RAM");

// Expand one display stripe without a second display-sized canvas.
inline bool expand(const uint16_t (&src)[Pixels], size_t y,
                   uint16_t (&dst)[RowPixels * StripeRows]) {
    if (y > RowCount - StripeRows) return false;
    for (size_t row = 0; row < StripeRows; ++row) {
        const size_t base = ((y + row) / 2) * Width;
        for (size_t x = 0; x < RowPixels; ++x)
            dst[row * RowPixels + x] = src[base + x / 2];
    }
    return true;
}
}
