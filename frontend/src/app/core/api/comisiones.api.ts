import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { ComisionBD } from './dto';

/** Cuerpo de `POST /comisiones/{id}/cheque`. */
export interface ChequeNuevoDTO {
  numero: string;
  /** AAAA-MM-DD */
  fechaEmision: string;
}

/** Comisiones de distribuidores (RF-09, RF-10, RF-11). */
@Injectable({ providedIn: 'root' })
export class ComisionesApi {
  private readonly http = inject(HttpClient);
  private readonly base = environment.apiBase;

  /** `GET /comisiones?mes=AAAA-MM` (CALCULAR_COMISIONES o REGISTRAR_CHEQUES). Sin mes, todas. */
  listar(mes = ''): Observable<ComisionBD[]> {
    const params = mes ? new HttpParams().set('mes', mes) : undefined;
    return this.http.get<ComisionBD[]>(`${this.base}/comisiones`, { params });
  }

  /** `POST /comisiones/calculo` (CALCULAR_COMISIONES); 201 `{ mes, liquidadas }`. */
  calcular(mes: string): Observable<{ mes: string; liquidadas: number }> {
    return this.http.post<{ mes: string; liquidadas: number }>(`${this.base}/comisiones/calculo`, {
      mes,
    });
  }

  /** `POST /comisiones/{id}/cheque` (REGISTRAR_CHEQUES); 201. */
  registrarCheque(id: number, datos: ChequeNuevoDTO): Observable<unknown> {
    return this.http.post<unknown>(`${this.base}/comisiones/${id}/cheque`, datos);
  }

  /** `GET /distribuidores/me/comisiones` (sesión de distribuidor), mes descendente. */
  mias(): Observable<ComisionBD[]> {
    return this.http.get<ComisionBD[]>(`${this.base}/distribuidores/me/comisiones`);
  }
}
