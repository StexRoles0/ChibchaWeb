import { Routes } from '@angular/router';
import { operacion, rol } from '../../core/guardas';
import { MigracionStore } from './migracion.store';

/** M-16 a M-20 (M-17, la bandeja, está en `/soporte`). El estado de la migración vive mientras se está en el área de administración. */
export const ADMIN_ROUTES: Routes = [
  {
    path: '',
    providers: [MigracionStore],
    children: [
      {
        path: '',
        pathMatch: 'full',
        canActivate: [operacion('MIGRAR_DATOS')],
        loadComponent: () => import('./inicio').then((m) => m.InicioAdmin),
      },
      {
        // M-16: CU-CON-01/02 los usa el administrador.
        path: 'consultas',
        canActivate: [operacion('CONSULTAR_REGISTROS'), rol('Administrador')],
        loadComponent: () => import('./consultas').then((m) => m.Consultas),
      },
      {
        path: 'migracion',
        canActivate: [operacion('MIGRAR_DATOS')],
        loadComponent: () => import('./migracion').then((m) => m.Migracion),
      },
      {
        path: 'contingencia',
        canActivate: [operacion('GESTIONAR_CONTINGENCIA')],
        loadComponent: () => import('./contingencia').then((m) => m.Contingencia),
      },
    ],
  },
];
