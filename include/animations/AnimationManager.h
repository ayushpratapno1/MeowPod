#pragma once

#include "CatAnimations.h"

class AnimationManager {
public:
  void reset(uint32_t now) {
    frame_ = 0;
    lastFrameAt_ = now;
    modeStartedAt_ = now;
  }

  void choose(MeowAnimations::Cat cat, uint32_t now) {
    selected_ = cat;
    reset(now);
  }

  void setAutoRotate(bool enabled, uint32_t now) {
    autoRotate_ = enabled;
    reset(now);
  }

  bool autoRotate() const { return autoRotate_; }
  MeowAnimations::Cat selected() const { return selected_; }

  void tick(uint32_t now) {
    if (autoRotate_ && now - modeStartedAt_ >= MeowAnimations::AUTO_SWITCH_MS) {
      selected_ = MeowAnimations::next(selected_);
      reset(now);
    }
    if (now - lastFrameAt_ >= MeowAnimations::FRAME_INTERVAL_MS) {
      lastFrameAt_ = now;
      ++frame_;
    }
  }

  void draw(Adafruit_GFX &canvas) const {
    MeowAnimations::draw(canvas, selected_, frame_);
  }

private:
  MeowAnimations::Cat selected_ = MeowAnimations::Cat::Dance;
  uint32_t frame_ = 0;
  uint32_t lastFrameAt_ = 0;
  uint32_t modeStartedAt_ = 0;
  bool autoRotate_ = true;
};
