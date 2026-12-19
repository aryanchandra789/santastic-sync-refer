# Glossary

  -----------------------------------------------------------------------
  Term                                Meaning
  ----------------------------------- -----------------------------------
  Event                               One independent Secret Santa
                                      exchange

  Organizer                           User who creates/administers an
                                      event; also a participant

  Participant                         User who joins an event

  Giver / Santa                       Participant who gives a gift

  Recipient                           Participant who receives a gift

  Assignment                          Directed edge from giver to
                                      recipient

  Assignment graph                    Complete set of event assignments;
                                      highly secret

  Previous-year recipient             Person the participant gave a gift
                                      to last year

  Directed pairing                    An ordered giver-to-recipient
                                      relationship, such as A → B

  Same-city rule                      Prohibition on pairing participants
                                      with the same normalized
                                      city-and-country identity

  Perfect matching                    Complete one-to-one assignment
                                      where each active participant gives
                                      once and receives once

  Feasibility                         Whether a valid complete assignment
                                      exists under the rules

  Initial draw                        First assignment generation for an
                                      event

  Dropout / withdrawal                Participant leaves an event after
                                      joining

  Recovery                            Recompute a valid assignment after
                                      a post-draw withdrawal

  Minimum disruption                  Minimize changed existing
                                      assignments among valid recovery
                                      solutions

  Assignment version                  Immutable published snapshot of an
                                      event's assignment mapping

  Privacy / mystery                   Participants cannot inspect other
                                      assignments or discover who drew
                                      them

  V1 / MVP                            Hackathon product scope

  V2                                  Deferred anonymous messaging and
                                      gift commitment protection

  LOCKED                              Product owner has explicitly
                                      confirmed the decision

  PROPOSED                            Recommended but not fully approved
                                      implementation detail

  OPEN / TBD                          Requires confirmation; must not be
                                      silently assumed
  -----------------------------------------------------------------------
