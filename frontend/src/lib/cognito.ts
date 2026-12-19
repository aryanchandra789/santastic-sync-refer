/**
 * Direct HTTPS client for Amazon Cognito User Pools.
 *
 * Per AGENTS.md ("Do not couple business logic to Amplify-specific client abstractions"):
 * Communicates directly with the AWS Cognito Identity Provider JSON-RPC endpoint
 * without third-party SDK bloat or secret leakage.
 */

export interface CognitoClientConfig {
  region: string;
  userPoolId: string;
  appClientId: string;
}

export class CognitoAuthError extends Error {
  readonly code: string;

  constructor(message: string, code: string) {
    super(message);
    this.name = 'CognitoAuthError';
    this.code = code;
  }
}

function cognitoEndpoint(region: string): string {
  return `https://cognito-idp.${region.trim()}.amazonaws.com/`;
}

function mapCognitoError(rawType: string, rawMessage?: string): CognitoAuthError {
  const shortType = rawType.includes('#') ? rawType.split('#')[1] : rawType;
  switch (shortType) {
    case 'UserNotConfirmedException':
      return new CognitoAuthError(
        'Please verify your email address with the confirmation code sent to your inbox.',
        'UserNotConfirmedException'
      );
    case 'NotAuthorizedException':
    case 'UserNotFoundException':
      return new CognitoAuthError('Invalid email or password.', shortType);
    case 'UsernameExistsException':
      return new CognitoAuthError('An account with this email already exists.', shortType);
    case 'InvalidPasswordException':
      return new CognitoAuthError(
        'Password must be at least 8 characters and include uppercase, lowercase, and a number.',
        shortType
      );
    case 'CodeMismatchException':
      return new CognitoAuthError('Invalid verification code. Please check and try again.', shortType);
    case 'ExpiredCodeException':
      return new CognitoAuthError(
        'This verification code has expired. Request a new code and try again.',
        shortType
      );
    case 'LimitExceededException':
    case 'TooManyRequestsException':
      return new CognitoAuthError(
        'Too many attempts. Please wait a moment before trying again.',
        shortType
      );
    default:
      return new CognitoAuthError(
        rawMessage || 'Authentication request could not be completed.',
        shortType || 'CognitoError'
      );
  }
}

async function callCognito<T>(
  region: string,
  operation: string,
  payload: Record<string, unknown>
): Promise<T> {
  const resp = await fetch(cognitoEndpoint(region), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/x-amz-json-1.1',
      'X-Amz-Target': `AWSCognitoIdentityProviderService.${operation}`,
    },
    body: JSON.stringify(payload),
  });

  const data = (await resp.json().catch(() => ({}))) as Record<string, unknown>;
  if (!resp.ok) {
    const errType = String(data.__type || data.code || 'CognitoError');
    const errMsg = typeof data.message === 'string' ? data.message : undefined;
    throw mapCognitoError(errType, errMsg);
  }
  return data as T;
}

export async function cognitoSignUp(params: {
  config: CognitoClientConfig;
  email: string;
  password: string;
  displayName: string;
}): Promise<{ userConfirmed: boolean; deliveryDestination?: string }> {
  const cleanEmail = params.email.trim().toLowerCase();
  const cleanName = params.displayName.trim();
  const res = await callCognito<{
    UserConfirmed?: boolean;
    CodeDeliveryDetails?: { Destination?: string };
  }>(params.config.region, 'SignUp', {
    ClientId: params.config.appClientId,
    Username: cleanEmail,
    Password: params.password,
    UserAttributes: [
      { Name: 'email', Value: cleanEmail },
      { Name: 'name', Value: cleanName },
    ],
  });

  return {
    userConfirmed: Boolean(res.UserConfirmed),
    deliveryDestination: res.CodeDeliveryDetails?.Destination,
  };
}

export async function cognitoConfirmSignUp(params: {
  config: CognitoClientConfig;
  email: string;
  code: string;
}): Promise<void> {
  await callCognito(params.config.region, 'ConfirmSignUp', {
    ClientId: params.config.appClientId,
    Username: params.email.trim().toLowerCase(),
    ConfirmationCode: params.code.trim(),
  });
}

export async function cognitoResendConfirmationCode(params: {
  config: CognitoClientConfig;
  email: string;
}): Promise<void> {
  await callCognito(params.config.region, 'ResendConfirmationCode', {
    ClientId: params.config.appClientId,
    Username: params.email.trim().toLowerCase(),
  });
}

export async function cognitoSignIn(params: {
  config: CognitoClientConfig;
  email: string;
  password: string;
}): Promise<{ idToken: string; accessToken: string; refreshToken?: string }> {
  const res = await callCognito<{
    ChallengeName?: string;
    AuthenticationResult?: {
      IdToken?: string;
      AccessToken?: string;
      RefreshToken?: string;
    };
  }>(params.config.region, 'InitiateAuth', {
    AuthFlow: 'USER_PASSWORD_AUTH',
    ClientId: params.config.appClientId,
    AuthParameters: {
      USERNAME: params.email.trim().toLowerCase(),
      PASSWORD: params.password,
    },
  });

  if (res.ChallengeName || !res.AuthenticationResult?.IdToken || !res.AuthenticationResult?.AccessToken) {
    throw new CognitoAuthError(
      'Additional account verification is required to sign in.',
      res.ChallengeName || 'ChallengeRequired'
    );
  }

  return {
    idToken: res.AuthenticationResult.IdToken,
    accessToken: res.AuthenticationResult.AccessToken,
    refreshToken: res.AuthenticationResult.RefreshToken,
  };
}

export async function cognitoRefreshSession(params: {
  config: CognitoClientConfig;
  refreshToken: string;
}): Promise<{ idToken: string; accessToken: string }> {
  const res = await callCognito<{
    AuthenticationResult?: {
      IdToken?: string;
      AccessToken?: string;
    };
  }>(params.config.region, 'InitiateAuth', {
    AuthFlow: 'REFRESH_TOKEN_AUTH',
    ClientId: params.config.appClientId,
    AuthParameters: {
      REFRESH_TOKEN: params.refreshToken,
    },
  });

  if (!res.AuthenticationResult?.IdToken || !res.AuthenticationResult?.AccessToken) {
    throw new CognitoAuthError('Session expired. Please sign in again.', 'NotAuthorizedException');
  }

  return {
    idToken: res.AuthenticationResult.IdToken,
    accessToken: res.AuthenticationResult.AccessToken,
  };
}

export async function cognitoForgotPassword(params: {
  config: CognitoClientConfig;
  email: string;
}): Promise<void> {
  await callCognito(params.config.region, 'ForgotPassword', {
    ClientId: params.config.appClientId,
    Username: params.email.trim().toLowerCase(),
  });
}

export async function cognitoConfirmForgotPassword(params: {
  config: CognitoClientConfig;
  email: string;
  code: string;
  newPassword: string;
}): Promise<void> {
  await callCognito(params.config.region, 'ConfirmForgotPassword', {
    ClientId: params.config.appClientId,
    Username: params.email.trim().toLowerCase(),
    ConfirmationCode: params.code.trim(),
    Password: params.newPassword,
  });
}

export async function cognitoGlobalSignOut(params: {
  region: string;
  accessToken: string;
}): Promise<void> {
  await callCognito(params.region, 'GlobalSignOut', {
    AccessToken: params.accessToken,
  });
}
