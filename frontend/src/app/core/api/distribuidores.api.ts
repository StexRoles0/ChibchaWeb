import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { DatosDistribuidor, ResultadoOperacion, ResultadoValidacion } from './dto';

/** ServicioDistribuidores (permiso GESTIONAR_DISTRIBUIDORES). */
@Injectable({ providedIn: 'root' })
export class DistribuidoresApi {
  private readonly http = inject(HttpClient);
  private readonly base = environment.apiBase;

  /** `POST /distribuidores/validacion` → `validarDistribuidor`. */
  validarDistribuidor(datos: DatosDistribuidor): Observable<ResultadoValidacion> {
    return this.http.post<ResultadoValidacion>(`${this.base}/distribuidores/validacion`, datos);
  }

  /** `POST /distribuidores` → `crearDistribuidor`; 201, `idGenerado` es el id (el código se ve en el detalle). */
  crearDistribuidor(datos: DatosDistribuidor): Observable<ResultadoOperacion> {
    return this.http.post<ResultadoOperacion>(`${this.base}/distribuidores`, datos);
  }

  /** `PUT /distribuidores/{id}` → `modificarDistribuidor`. */
  modificarDistribuidor(id: number, datos: DatosDistribuidor): Observable<ResultadoOperacion> {
    return this.http.put<ResultadoOperacion>(`${this.base}/distribuidores/${id}`, datos);
  }

  /** `DELETE /distribuidores/{id}` → `eliminarDistribuidor` (baja lógica). */
  eliminarDistribuidor(id: number): Observable<ResultadoOperacion> {
    return this.http.delete<ResultadoOperacion>(`${this.base}/distribuidores/${id}`);
  }
}
