# 0005. Second facteur par code TOTP

Statut : acceptée, décembre 2026

## Contexte

L'accès aux données de santé impose une authentification forte. Les options étudiées : code TOTP dans une application d'authentification, ou clés d'accès (passkeys, WebAuthn).

## Décision

Code TOTP (RFC 6238), configuré à la première connexion par QR code. Un code accepté ne peut pas être réutilisé, et les échecs comptent dans le verrouillage du compte.

## Conséquences

- Fonctionne avec toutes les applications d'authentification et se démontre facilement.
- Un code TOTP peut être saisi sur un faux site : ce n'est pas résistant à l'hameçonnage. Les clés d'accès sont la suite logique.
- Le secret est chiffré en base ; perdre la clé de chiffrement oblige à reconfigurer le second facteur de chaque compte.
