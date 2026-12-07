import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  DatosSolicitudDominio,
  ResultadoEnvio,
  ResultadoOperacion,
  ResultadoValidacion,
} from './dto';

export const EXTENSIONES_DOMINIO = ['.com', '.co', '.net', '.org'] as const;
export type ExtensionDominio = (typeof EXTENSIONES_DOMINIO)[number];

/** Cuerpo de los tres endpoints: el `idCliente` sale de la sesión. */
export type SolicitudDominio = Omit<DatosSolicitudDominio, 'idCliente'>;

/** ServicioDominios (permiso EsCliente). */
@Injectable({ providedIn: 'root' })
export class DominiosApi {
  private readonly http = inject(HttpClient);
  private readonly base = environment.apiBase;

  /** `POST /dominios/solicitudes/validacion` → `validarSolicitud`. */
  validarSolicitud(solicitud: SolicitudDominio): Observable<ResultadoValidacion> {
    return this.http.post<ResultadoValidacion>(
      `${this.base}/dominios/solicitudes/validacion`,
      solicitud,
    );
  }

  /** `POST /dominios/solicitudes` → `registrarSolicitudDominio` (después de `envio`, con el estado recordado; D-27); 201 o 202 en contingencia. */
  registrarSolicitudDominio(solicitud: SolicitudDominio): Observable<ResultadoOperacion> {
    return this.http.post<ResultadoOperacion>(`${this.base}/dominios/solicitudes`, solicitud);
  }

  /** `POST /dominios/solicitudes/envio` → `generarYEnviarSolicitudXML` (`ENVIADA` o `PENDIENTE_REENVIO`). */
  generarYEnviarSolicitudXML(solicitud: SolicitudDominio): Observable<ResultadoEnvio> {
    return this.http.post<ResultadoEnvio>(`${this.base}/dominios/solicitudes/envio`, solicitud);
  }
}
