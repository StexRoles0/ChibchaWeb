import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { ResultadoConsulta } from './dto';

/** `tipoEntidad` es texto, como en el modelo. TICKET solo admite detalle (permiso ATENDER_TICKETS). */
export const TIPOS_CONSULTA = ['CLIENTE', 'EMPLEADO', 'DISTRIBUIDOR'] as const;
export type TipoConsulta = (typeof TIPOS_CONSULTA)[number];

/** ServicioConsultas: CLIENTE/EMPLEADO/DISTRIBUIDOR con CONSULTAR_REGISTROS. */
@Injectable({ providedIn: 'root' })
export class ConsultasApi {
  private readonly http = inject(HttpClient);
  private readonly base = environment.apiBase;

  /** `GET /consultas/{tipoEntidad}` → `consultarListado` (`registros`). El filtro se hace en la pantalla. */
  consultarListado(tipoEntidad: TipoConsulta): Observable<ResultadoConsulta> {
    return this.http.get<ResultadoConsulta>(`${this.base}/consultas/${tipoEntidad}`);
  }

  /** `GET /consultas/{tipoEntidad}/{id}` → `consultarDetalle` (`detalleRegistro`). */
  consultarDetalle(
    tipoEntidad: TipoConsulta | 'TICKET',
    id: number,
  ): Observable<ResultadoConsulta> {
    return this.http.get<ResultadoConsulta>(`${this.base}/consultas/${tipoEntidad}/${id}`);
  }
}
