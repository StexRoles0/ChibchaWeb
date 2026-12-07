import { HttpErrorResponse, HttpInterceptorFn, HttpResponse } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, tap, throwError } from 'rxjs';
import { environment } from '../../environments/environment';
import { SesionStore } from './auth/sesion.store';
import { ContingenciaStore } from './contingencia.store';
import { aErrorApi } from './errores';

/** Manda la cookie de sesión en las peticiones a la API. */
export const credencialesInterceptor: HttpInterceptorFn = (req, next) =>
  req.url.startsWith(environment.apiBase) ? next(req.clone({ withCredentials: true })) : next(req);

/**
 * 401 → /acceso, 403 → /no-autorizado, 503 → banner de servicio no disponible, 202 → aviso de
 * solicitud recibida. El callback OAuth lo maneja su pantalla (401, 403 `USUARIO_INACTIVO` y
 * `ACCESO_BLOQUEADO` se muestran en M-01).
 */
export const erroresInterceptor: HttpInterceptorFn = (req, next) => {
  const router = inject(Router);
  const sesion = inject(SesionStore);
  const contingencia = inject(ContingenciaStore);

  return next(req).pipe(
    tap((ev) => {
      if (ev instanceof HttpResponse && ev.status === 202) contingencia.recibida();
    }),
    catchError((err: HttpErrorResponse) => {
      const error = aErrorApi(err);
      // GET /auth/sesion sin sesión es normal al arrancar: no redirige.
      const esConsultaSesion = req.url.endsWith('/auth/sesion');
      if (req.url.endsWith('/auth/oauth/callback')) {
        return throwError(() => error);
      }
      if (err.status === 401 && !esConsultaSesion) {
        sesion.establecer(null);
        void router.navigateByUrl('/acceso');
      } else if (err.status === 403) {
        void router.navigateByUrl('/no-autorizado');
      } else if (err.status === 503) {
        contingencia.noDisponible();
      }
      return throwError(() => error);
    }),
  );
};
