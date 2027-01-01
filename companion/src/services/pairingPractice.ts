import type { BleStage } from './phone.ts';

// Only synthetic data lives here. No access to the native reader or real sessions.
type Step = BleStage | 'ready' | 'missing' | 'lost' | 'ended';
export type Practice = {
  step: Step;
  attempt: number;
  missing: boolean;
  wrongPin: boolean;
};
export const initialPractice: Practice = {
  step: 'ready', attempt: 0, missing: false, wrongPin: false,
};

type Action =
  | { type: 'start'; missing?: boolean }
  | { type: 'advance'; attempt: number; from: 'scanning' | 'connecting' | 'confirm' }
  | { type: 'pin'; value: string }
  | { type: 'share' | 'disconnect' | 'drop' | 'cancel' };

export const samplePins = ['328104', '615072'] as const;
export function samplePin(state: Practice) {
  return samplePins[state.attempt % samplePins.length];
}

export function practiceStep(state: Practice, action: Action): Practice {
  const { step } = state;
  switch (action.type) {
    case 'start':
      if (!['ready', 'missing', 'lost', 'ended'].includes(step)) return state;
      return { ...initialPractice, step:'scanning', attempt: state.attempt + 1, missing: !!action.missing };
    case 'advance':
      if (state.attempt !== action.attempt || step !== action.from) return state;
      if (step === 'confirm') return { ...state, step:'ended' };
      return { ...state, step: step === 'connecting' ? 'pairing' : state.missing ? 'missing' : 'connecting' };
    case 'pin':
      if (step !== 'pairing') return state;
      return action.value === samplePin(state)
        ? { ...state, step:'confirm', wrongPin:false } : { ...state, wrongPin:true };
    case 'share':
      return step === 'confirm' ? { ...state, step:'sharing' } : state;
    case 'drop':
    case 'disconnect':
      return step === 'sharing' ? { ...state, step:action.type === 'drop' ? 'lost' : 'ended' } : state;
    case 'cancel':
      return { ...initialPractice, attempt:state.attempt };
  }
}
