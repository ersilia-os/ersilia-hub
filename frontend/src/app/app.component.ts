import { Component, inject, OnInit, signal, Signal } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { RequestsListComponent } from './requests-list/requests-list.component';
import { NotificationsComponent } from './notifications/notifications.component';
import { AuthService, hasPermission } from '../services/auth.service';
import { LoginComponent } from './login/login.component';
import { MatIconModule } from '@angular/material/icon';
import { AppPermissions, EmptyPermissions } from '../objects/auth';
import { MenuComponent } from './menu/menu.component';
import { User } from '../objects/user';
import { MatDialog } from '@angular/material/dialog';
import { UserInfoPopupComponent } from './user/info-popup/info-popup.component';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [
    RouterOutlet, RequestsListComponent,
    NotificationsComponent, LoginComponent,
    MatIconModule, MenuComponent],
  templateUrl: './app.component.html',
  styleUrl: './app.component.scss'
})
export class AppComponent implements OnInit {
  title = 'ersilia-hub';

  private authService = inject(AuthService);
  readonly dialog = inject(MatDialog);

  sessionDetails: Signal<SessionDetails>;
  user: Signal<User | undefined>;
  appPermissions: Signal<AppPermissions> = signal(EmptyPermissions());

  menuExpanded: boolean = false;

  constructor() {
    this.sessionDetails = this.authService.computeUserSessionSignal(session => {
      return {
        authed: session != null
      };
    })
    this.user = this.authService.getUserSignal();
    this.appPermissions = this.authService.computePermissionsSignal(p => {
      return {
        canViewMenu: true, // always allow menu since we have some public routes
        canViewStats: hasPermission(p, ["ADMIN"]),
        canManageRequests: hasPermission(p, ["ADMIN"]),
        canManageInstances: hasPermission(p, ["ADMIN"]),
        canManageUsers: hasPermission(p, ["ADMIN"])
      }
    });
  }

  ngOnInit() {
    this.authService.init();
  }

  toggleMenu() {
    this.menuExpanded = !this.menuExpanded;
  }

  openUserDialog() {
    this.dialog.open(UserInfoPopupComponent, {
      enterAnimationDuration: '300ms',
      exitAnimationDuration: '300ms',
      panelClass: 'dialog-panel',
      data: this.user()!,
    });
  }
}

interface SessionDetails {
  authed: boolean;
}
