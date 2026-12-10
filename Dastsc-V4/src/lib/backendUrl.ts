/**
 * Dirección del backend Nexus (F20). Por defecto http://localhost:8000; se puede cambiar con
 * VITE_NEXUS_API en Dastsc-V4/.env.local (el backend solo escucha en este PC).
 */
const configured = (import.meta.env.VITE_NEXUS_API ?? '').trim().replace(/\/+$/, '');

export const NEXUS_API_BASE: string = configured || 'http://localhost:8000';

export const NEXUS_WS_URL = `${NEXUS_API_BASE.replace(/^http/, 'ws')}/ws/telemetry`;
