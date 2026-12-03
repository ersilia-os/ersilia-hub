-- Guest (anonymous) login has been removed. Delete any remaining guest sessions so they
-- cannot be reused, since session validation does not check AuthType.
DELETE FROM UserSession WHERE AuthType = 'ErsiliaAnonymous';
