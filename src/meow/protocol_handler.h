#pragma once
#include "MeowLink.h"
namespace meow {
void notifyDisplayChange();
void handlePacket(const MeowLink::Packet& p);
void releaseHost();
void checkHostTimeout();
}
