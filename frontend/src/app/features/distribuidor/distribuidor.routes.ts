import { Routes } from '@angular/router';
import { esDistribuidor } from '../../core/guardas';

/** Portal del distribuidor (RF-11). */
export const DISTRIBUIDOR_ROUTES: Routes = [
  {
    path: '',
    pathMatch: 'full',
    canActivate: [esDistribuidor],
    loadComponent: () => import('./mis-comisiones').then((m) => m.MisComisiones),
  },
];
