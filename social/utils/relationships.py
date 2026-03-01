from social.models import FollowRequest

def get_followers(author):
    """
    Returns a list of Authors who follow the given author.
    Only includes accepted follow requests.
    """
    requests = FollowRequest.objects.filter(
        object=author,
        status=FollowRequest.Status.ACCEPTED
    ).select_related('actor')
    return [req.actor for req in requests]

def get_following(author):
    """
    Returns a list of Authors that the given author follows.
    Only includes accepted follow requests.
    """
    requests = FollowRequest.objects.filter(
        actor=author,
        status=FollowRequest.Status.ACCEPTED
    ).select_related('object')
    return [req.object for req in requests]

def get_friends(author):
    """
    Returns a list of Authors who have a mutual approved following
    with the given author.
    """
    followers = get_followers(author)
    following_ids = {a.id for a in get_following(author)}
    return [a for a in followers if a.id in following_ids]
