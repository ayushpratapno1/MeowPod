#pragma once
#include "MeowLink.h"
namespace meow {
void handlePacket(const MeowLink::Packet& p);
void checkHostTimeout();
}
