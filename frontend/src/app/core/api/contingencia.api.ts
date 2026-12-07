import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { ResultadoOperacion } from './dto';

export const ALGORITMOS = ['AES', 'ChaCha20', 'Camellia', 'Twofish'] as const;
export type Algoritmo = (typeof ALGORITMOS)[number];

/** ServicioContingencia (permiso GESTIONAR_CONTINGENCIA). */
@Injectable({ providedIn: 'root' })
export class ContingenciaApi {
  private readonly http = inject(HttpClient);
  private readonly base = environment.apiBase;

  /** `PUT /contingencia/algoritmo` → `cambiarAlgoritmoCifrado` (vuelve a cifrar los pendientes). */
  cambiarAlgoritmoCifrado(nombre: Algoritmo): Observable<ResultadoOperacion> {
    return this.http.put<ResultadoOperacion>(`${this.base}/contingencia/algoritmo`, { nombre });
  }

  /** `POST /contingencia/sincronizacion` → `sincronizarRespaldo` (`mensaje` con cuántos sincronizó). */
  sincronizarRespaldo(): Observable<ResultadoOperacion> {
    return this.http.post<ResultadoOperacion>(`${this.base}/contingencia/sincronizacion`, {});
  }
}
