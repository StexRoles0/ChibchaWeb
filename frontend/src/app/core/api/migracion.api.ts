import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  LogSimulacion,
  ReporteMigracion,
  ResultadoMigracion,
  ResultadoOperacion,
  ResultadoSimulacion,
} from './dto';

/** ServicioMigracion (permiso MIGRAR_DATOS). */
@Injectable({ providedIn: 'root' })
export class MigracionApi {
  private readonly http = inject(HttpClient);
  private readonly base = environment.apiBase;

  /** `POST /migraciones/simulacion` → `simularMigracion(idSesion)`; 201. */
  simularMigracion(): Observable<ResultadoSimulacion> {
    return this.http.post<ResultadoSimulacion>(`${this.base}/migraciones/simulacion`, {});
  }

  /** `GET /migraciones/{id}/log` → `generarLogSimulacion`. */
  generarLogSimulacion(id: number): Observable<LogSimulacion> {
    return this.http.get<LogSimulacion>(`${this.base}/migraciones/${id}/log`);
  }

  /** `POST /migraciones/{id}/ejecucion` → `ejecutarMigracion` (`EJECUTADA` o `REVERTIDA`). */
  ejecutarMigracion(id: number): Observable<ResultadoMigracion> {
    return this.http.post<ResultadoMigracion>(`${this.base}/migraciones/${id}/ejecucion`, {});
  }

  /** `GET /migraciones/{id}/reporte` → `generarReporteFinal`. */
  generarReporteFinal(id: number): Observable<ReporteMigracion> {
    return this.http.get<ReporteMigracion>(`${this.base}/migraciones/${id}/reporte`);
  }

  /** `POST /migraciones/{id}/cancelacion` → `cancelarMigracion`. */
  cancelarMigracion(id: number): Observable<ResultadoOperacion> {
    return this.http.post<ResultadoOperacion>(`${this.base}/migraciones/${id}/cancelacion`, {});
  }
}
