import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  DatosPerfil,
  DatosRegistro,
  ResultadoConsulta,
  ResultadoConsultaUsuario,
  ResultadoOperacion,
  ResultadoValidacion,
  ResultadoVerificacionCodigo,
} from './dto';

/** Cuerpo de `POST /auth/oauth/callback`. */
export interface CallbackOAuth {
  codigo: string;
  estado: string;
}

/** `DatosRegistro` tal como lo manda el navegador: sin `cuenta` (sale de la sesión). */
export type RegistroEnviado = Omit<DatosRegistro, 'cuenta'>;
/** Primer paso del registro: todavía no hay paquete, plan ni pago. */
export type RegistroParcial = { perfil: DatosPerfil } & Partial<Omit<RegistroEnviado, 'perfil'>>;

/** ServicioAcceso: acceso, sesión, registro y catálogo del registro. */
@Injectable({ providedIn: 'root' })
export class AccesoApi {
  private readonly http = inject(HttpClient);
  private readonly base = environment.apiBase;

  /** `GET /auth/oauth/inicio[?correo=]` → URL a la que hay que redirigir. */
  oauthInicio(correo?: string): Observable<{ url: string }> {
    const params = correo ? new HttpParams().set('correo', correo) : undefined;
    return this.http.get<{ url: string }>(`${this.base}/auth/oauth/inicio`, { params });
  }

  /** `POST /auth/oauth/callback` → `iniciarSesion` y `determinarRol`. */
  callback(cuerpo: CallbackOAuth): Observable<ResultadoConsultaUsuario> {
    return this.http.post<ResultadoConsultaUsuario>(`${this.base}/auth/oauth/callback`, cuerpo);
  }

  sesion(): Observable<ResultadoConsultaUsuario> {
    return this.http.get<ResultadoConsultaUsuario>(`${this.base}/auth/sesion`);
  }

  logout(): Observable<void> {
    return this.http.post<void>(`${this.base}/auth/logout`, {});
  }

  /** `GET /catalogo/paquetes` → `consultarPaquetes` (`id|nombre|tarifaMensual|descripcion`). */
  paquetes(): Observable<ResultadoConsulta> {
    return this.http.get<ResultadoConsulta>(`${this.base}/catalogo/paquetes`);
  }

  /** `GET /catalogo/planes` → `consultarPlanes` (`id|nombre|meses|descuento`). */
  planes(): Observable<ResultadoConsulta> {
    return this.http.get<ResultadoConsulta>(`${this.base}/catalogo/planes`);
  }

  /** `POST /auth/registro/validacion` → `validarRegistro` (sin `pago`). */
  validarRegistro(registro: RegistroParcial): Observable<ResultadoValidacion> {
    return this.http.post<ResultadoValidacion>(`${this.base}/auth/registro/validacion`, registro);
  }

  /** `POST /auth/registro/validacion-pago` → `validarDatosPago`. */
  validarDatosPago(registro: RegistroEnviado): Observable<ResultadoValidacion> {
    return this.http.post<ResultadoValidacion>(
      `${this.base}/auth/registro/validacion-pago`,
      registro,
    );
  }

  /** `POST /auth/registro/codigo-distribuidor` → `verificarCodigoDistribuidor`. */
  verificarCodigoDistribuidor(codigoDistribuidor: string): Observable<ResultadoVerificacionCodigo> {
    return this.http.post<ResultadoVerificacionCodigo>(
      `${this.base}/auth/registro/codigo-distribuidor`,
      { codigoDistribuidor },
    );
  }

  /** `POST /auth/registro` → `registrarse`; 201 con la sesión ya abierta. */
  registrarse(registro: RegistroEnviado): Observable<ResultadoOperacion> {
    return this.http.post<ResultadoOperacion>(`${this.base}/auth/registro`, registro);
  }
}
