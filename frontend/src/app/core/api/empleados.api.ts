import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { DatosEmpleado, ResultadoConsulta, ResultadoOperacion, ResultadoValidacion } from './dto';

/** ServicioEmpleados (permiso GESTIONAR_EMPLEADOS). */
@Injectable({ providedIn: 'root' })
export class EmpleadosApi {
  private readonly http = inject(HttpClient);
  private readonly base = environment.apiBase;

  /** `GET /catalogo/roles` → `consultarRoles` (`id|nombre`). */
  consultarRoles(): Observable<ResultadoConsulta> {
    return this.http.get<ResultadoConsulta>(`${this.base}/catalogo/roles`);
  }

  /** `POST /empleados/validacion` → `validarEmpleado`. */
  validarEmpleado(datos: DatosEmpleado): Observable<ResultadoValidacion> {
    return this.http.post<ResultadoValidacion>(`${this.base}/empleados/validacion`, datos);
  }

  /** `POST /empleados` → `crearEmpleado`; 201. */
  crearEmpleado(datos: DatosEmpleado): Observable<ResultadoOperacion> {
    return this.http.post<ResultadoOperacion>(`${this.base}/empleados`, datos);
  }

  /** `PUT /empleados/{id}` → `modificarEmpleado`. */
  modificarEmpleado(id: number, datos: DatosEmpleado): Observable<ResultadoOperacion> {
    return this.http.put<ResultadoOperacion>(`${this.base}/empleados/${id}`, datos);
  }

  /** `DELETE /empleados/{id}` → `eliminarEmpleado` (baja lógica). */
  eliminarEmpleado(id: number): Observable<ResultadoOperacion> {
    return this.http.delete<ResultadoOperacion>(`${this.base}/empleados/${id}`);
  }
}
