import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  CambiosPerfil,
  DatosPago,
  DatosPerfil,
  ResultadoOperacion,
  ResultadoValidacion,
} from './dto';

/** ServicioClientes: el perfil del cliente en sesión (el `idCliente` sale de la sesión). */
@Injectable({ providedIn: 'root' })
export class ClientesApi {
  private readonly http = inject(HttpClient);
  private readonly base = environment.apiBase;

  /** `GET /clientes/me` → `consultarPerfil`. */
  consultarPerfil(): Observable<CambiosPerfil> {
    return this.http.get<CambiosPerfil>(`${this.base}/clientes/me`);
  }

  /** `POST /clientes/me/validacion-perfil` → `validarDatosPerfil`. */
  validarDatosPerfil(datos: DatosPerfil): Observable<ResultadoValidacion> {
    return this.http.post<ResultadoValidacion>(`${this.base}/clientes/me/validacion-perfil`, datos);
  }

  /** `POST /clientes/me/validacion-pago` → `validarDatosPago`. */
  validarDatosPago(datos: DatosPago): Observable<ResultadoValidacion> {
    return this.http.post<ResultadoValidacion>(`${this.base}/clientes/me/validacion-pago`, datos);
  }

  /** `PATCH /clientes/me` → `guardarCambios`. `cambios` trae una sola parte (RN-14). */
  guardarCambios(cambios: CambiosPerfil): Observable<ResultadoOperacion> {
    return this.http.patch<ResultadoOperacion>(`${this.base}/clientes/me`, cambios);
  }

  /** `POST /clientes/me/verificacion-correo` → `verificarCorreo` (CLI-02). */
  verificarCorreo(correoIngresado: string): Observable<ResultadoValidacion> {
    return this.http.post<ResultadoValidacion>(`${this.base}/clientes/me/verificacion-correo`, {
      correoIngresado,
    });
  }

  /** `DELETE /clientes/me` → `eliminarPerfil` (cierra la sesión si `exito`). */
  eliminarPerfil(): Observable<ResultadoOperacion> {
    return this.http.delete<ResultadoOperacion>(`${this.base}/clientes/me`);
  }
}
