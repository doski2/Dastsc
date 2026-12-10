export interface CommandAck {
  ok: boolean;
  command?: string;
  value?: number;
  error?: string;
  line?: string;
  /** Tipo de ACK WS: COMMAND_ACK (respuesta a una petición) o AUTO_COMMAND_ACK (backend AUTO). */
  ackType?: 'COMMAND_ACK' | 'AUTO_COMMAND_ACK';
  /** Petición WS a la que responde (COMMAND, SELECT_PROFILE, SET_POLICY…). */
  requestType?: string;
}

/** ACK de un mando de control enviado desde la UI (AUTO frontend). */
export function isControlCommandFailure(ack: CommandAck | null): boolean {
  if (!ack || ack.ok) return false;
  return ack.ackType === 'COMMAND_ACK' && ack.requestType === 'COMMAND';
}
