import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { DatosTicket, ResultadoConsulta, ResultadoOperacion, ResultadoValidacion } from './dto';

/** Cuerpo de los tickets: el `idUsuario` sale de la sesión. */
export type TicketEnviado = Omit<DatosTicket, 'idUsuario'>;

/** ServicioSoporte. */
@Injectable({ providedIn: 'root' })
export class SoporteApi {
  private readonly http = inject(HttpClient);
  private readonly base = environment.apiBase;

  /** `POST /tickets/validacion` → `validarTicket`. */
  validarTicket(datos: TicketEnviado): Observable<ResultadoValidacion> {
    return this.http.post<ResultadoValidacion>(`${this.base}/tickets/validacion`, datos);
  }

  /** `POST /tickets` → `registrarTicket`; 201, `idGenerado` = número. */
  registrarTicket(datos: TicketEnviado): Observable<ResultadoOperacion> {
    return this.http.post<ResultadoOperacion>(`${this.base}/tickets`, datos);
  }

  /** `GET /tickets/diarios?fecha=AAAA-MM-DD` → `consultarTicketsDiario` (`id|categoria|nivel|estado|fechaCreacion`). */
  consultarTicketsDiario(fecha: string): Observable<ResultadoConsulta> {
    return this.http.get<ResultadoConsulta>(`${this.base}/tickets/diarios`, {
      params: new HttpParams().set('fecha', fecha),
    });
  }

  /** `POST /tickets/{id}/resolver` → `marcarResuelto`. */
  marcarResuelto(id: number, observacion: string): Observable<ResultadoOperacion> {
    return this.http.post<ResultadoOperacion>(`${this.base}/tickets/${id}/resolver`, {
      observacion,
    });
  }

  /** `POST /tickets/{id}/escalar` → `escalarTicket`. */
  escalarTicket(id: number, observacion: string): Observable<ResultadoOperacion> {
    return this.http.post<ResultadoOperacion>(`${this.base}/tickets/${id}/escalar`, {
      observacion,
    });
  }
}
